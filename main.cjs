'use strict';

const { app, BrowserWindow, Menu, dialog, ipcMain, session, shell } = require('electron');
const { mkdirSync } = require('node:fs');
const { execFile } = require('node:child_process');
const path = require('node:path');
const { promisify } = require('node:util');
const { destination, themed } = require('./navigation.cjs');

const getAssets = promisify(execFile);
const ERROR_URL = 'vkdesktop://retry/';
const ISOLATED_WORLD = 700;
const sessionPath = path.join(app.getPath('userData'), '..', 'vk-desktop-electron');
// Electron adds the application name to the User-Agent. VK Messenger passes it to btoa().
app.setName('VK Desktop');
app.setDesktopName('local.vkdesktop.Client.desktop');
mkdirSync(sessionPath, { recursive: true, mode: 0o700 });
app.setPath('userData', sessionPath);
app.setPath('sessionData', sessionPath);

let mainWindow;
let settingsWindow;
let assets;
const browsers = new Map();

async function loadAssets(color) {
    const args = [path.join(__dirname, 'vk_theme.py')];
    if (color) args.push(color);
    const { stdout } = await getAssets('/usr/bin/python3', args);
    return JSON.parse(stdout);
}

function show(window) {
    if (!window || window.isDestroyed()) return;
    if (window.isMinimized()) window.restore();
    window.show();
    window.focus();
}

async function applyTheme(contents, expectedURL = contents.getURL()) {
    if (contents.isDestroyed() || contents.getURL() !== expectedURL || !themed(expectedURL)) return;
    const state = browsers.get(contents);
    if (state.cssKey) await contents.removeInsertedCSS(state.cssKey).catch(() => {});
    if (contents.isDestroyed() || contents.getURL() !== expectedURL) return;
    const key = await contents.insertCSS(assets.css, { cssOrigin: 'user' });
    if (contents.getURL() === expectedURL) state.cssKey = key;
}

function external(uri) {
    if (destination(uri) === 'external') shell.openExternal(uri).catch(() => {});
}

function errorPage(contents, message) {
    const state = browsers.get(contents);
    if (contents.isDestroyed() || state.error) return;
    state.error = true;
    const markup = `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; style-src 'unsafe-inline'">
      <style>body{display:grid;place-content:center;height:100vh;margin:0;text-align:center;
        font:16px system-ui;color:#eee;background:#211e28}a{color:${assets.accent}}</style>
      <p>${message}</p><a href="${ERROR_URL}">Повторить</a>`;
    contents.loadURL('data:text/html,' + encodeURIComponent(markup)).catch(() => {});
}

function load(contents, url, ignoreCache = false) {
    if (destination(url) !== 'internal') return;
    const state = browsers.get(contents);
    state.retryURL = url;
    state.error = false;
    if (ignoreCache && contents.getURL() === url) contents.reloadIgnoringCache();
    else contents.loadURL(url).catch(() => {});
}

function refresh(contents, ignoreCache) {
    const state = browsers.get(contents);
    if (state.error || !contents.getURL()) load(contents, state.retryURL);
    else if (ignoreCache) contents.reloadIgnoringCache();
    else contents.reload();
}

function themeDialog(parent) {
    if (settingsWindow && !settingsWindow.isDestroyed()) {
        show(settingsWindow);
        return;
    }
    const picker = new BrowserWindow({
        parent, modal: true, width: 410, height: 245, resizable: false, autoHideMenuBar: true,
        title: 'Цвет темы ВК Desktop', webPreferences: { sandbox: true }
    });
    settingsWindow = picker;
    picker.removeMenu();
    picker.on('closed', () => { settingsWindow = null; });
    picker.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    picker.webContents.on('will-navigate', async event => {
        event.preventDefault();
        if (event.url === 'vkdesktop://cancel/') {
            picker.close();
            return;
        }
        const match = /^vkdesktop:\/\/save\/([0-9a-f]{6})$/.exec(event.url);
        if (!match) return;
        try {
            assets = await loadAssets('#' + match[1]);
            await Promise.all([...browsers.keys()].map(contents => applyTheme(contents).catch(() => {})));
            if (!picker.isDestroyed()) picker.close();
        } catch {
            if (!picker.isDestroyed()) dialog.showMessageBox(picker, { type: 'error', message: 'Не удалось сохранить цвет' });
        }
    });
    const markup = `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-picker'">
      <title>Цвет темы</title><style>html{color-scheme:light dark}body{font:15px system-ui;padding:20px;margin:0}
        h1{font-size:20px;margin:0 0 18px}label,footer{display:flex;align-items:center;gap:12px}
        footer{margin-top:22px;justify-content:flex-end}button,a,input{font:inherit}
        button,a{border:1px solid GrayText;border-radius:6px;padding:7px 10px;color:CanvasText;
        background:Canvas;text-decoration:none}a.save{background:${assets.defaultAccent};color:#111}</style>
      <h1>Цвет темы</h1><label>Акцент <input id="color" type="color" value="${assets.accent}">
      <span id="hex">${assets.accent}</span></label>
      <footer><button id="reset">Лавандовый</button><a href="vkdesktop://cancel/">Отмена</a>
      <a class="save" id="save" href="vkdesktop://save/${assets.accent.slice(1)}">Сохранить</a></footer>
      <script nonce="picker">
        const color=document.getElementById('color'), hex=document.getElementById('hex'),
              save=document.getElementById('save');
        function update(){hex.textContent=color.value;save.href='vkdesktop://save/'+color.value.slice(1)}
        color.addEventListener('input',update);
        document.getElementById('reset').onclick=()=>{color.value='${assets.defaultAccent}';update()};
      </script>`;
    picker.loadURL('data:text/html,' + encodeURIComponent(markup)).catch(() => {});
}

function setupBrowser(window) {
    const contents = window.webContents;
    const state = { retryURL: assets.sections[0], error: false, cssKey: null };
    browsers.set(contents, state);
    contents.on('destroyed', () => browsers.delete(contents));
    contents.on('will-navigate', event => {
        if (destination(event.url) === 'internal') return;
        event.preventDefault();
        if (event.url === ERROR_URL && state.error) load(contents, state.retryURL);
    });
    contents.on('will-frame-navigate', event => {
        if (!event.isMainFrame && event.url !== 'about:blank' &&
            destination(event.url) !== 'internal') event.preventDefault();
    });
    contents.on('will-redirect', event => {
        if (event.isMainFrame && destination(event.url) !== 'internal') event.preventDefault();
    });
    contents.setWindowOpenHandler(({ url }) => {
        if (url !== 'about:blank' && destination(url) !== 'internal') return { action: 'deny' };
        return { action: 'allow', overrideBrowserWindowOptions: { frame: false, autoHideMenuBar: true } };
    });
    contents.on('did-create-window', child => {
        child.removeMenu();
        setupBrowser(child);
    });
    contents.on('did-start-navigation', event => {
        if (event.isMainFrame && !event.isSameDocument && destination(event.url) === 'internal') {
            state.retryURL = event.url;
            state.error = false;
            state.cssKey = null;
        }
    });
    contents.on('dom-ready', () => {
        const url = contents.getURL();
        if (!themed(url)) return;
        applyTheme(contents, url).catch(() => {});
        contents.executeJavaScriptInIsolatedWorld(ISOLATED_WORLD, [{ code: assets.avatarScript }]).catch(() => {});
    });
    contents.on('did-fail-load', (_event, code, _description, url, mainFrame) => {
        if (mainFrame && code !== -3 && destination(url) === 'internal') {
            errorPage(contents, 'Не удалось открыть ВК. Проверьте подключение и повторите попытку.');
        }
    });
    contents.on('render-process-gone', (_event, { reason }) => {
        if (reason !== 'clean-exit') {
            state.error = false;
            errorPage(contents, 'Страница ВК остановилась. Её можно открыть заново.');
        }
    });
    contents.on('context-menu', (_event, params) => {
        const items = [];
        if (params.isEditable) items.push({ role: 'cut' }, { role: 'copy' }, { role: 'paste' });
        else if (params.selectionText) items.push({ role: 'copy' });
        if (destination(params.linkURL) === 'external') {
            items.push({ label: 'Открыть в браузере', click: () => external(params.linkURL) });
        } else if (destination(params.linkURL) === 'internal') {
            items.push({ label: 'Открыть ссылку', click: () => load(contents, params.linkURL) });
        }
        if (items.length) items.push({ type: 'separator' });
        items.push({ label: 'Обновить', click: () => refresh(contents) },
                   { label: 'Цвет темы…', click: () => themeDialog(window) });
        Menu.buildFromTemplate(items).popup({ window });
    });
}

function createWindow() {
    mainWindow = new BrowserWindow({
        width: 1080, height: 760, title: 'ВК Desktop', frame: false, autoHideMenuBar: true,
        backgroundColor: '#211e28', webPreferences: {
            sandbox: true, contextIsolation: true, nodeIntegration: false,
            preload: path.join(__dirname, 'preload.cjs')
        }
    });
    mainWindow.removeMenu();
    setupBrowser(mainWindow);
    mainWindow.on('page-title-updated', event => event.preventDefault());
    mainWindow.on('closed', () => { mainWindow = null; });
    load(mainWindow.webContents, assets.sections[0]);
}

ipcMain.on('open-external', (event, url) => {
    if (typeof url === 'string' && browsers.has(event.sender) &&
        event.senderFrame === event.sender.mainFrame &&
        destination(event.senderFrame.url) === 'internal') external(url);
});

ipcMain.on('shortcut', (event, name) => {
    const contents = event.sender;
    const state = browsers.get(contents);
    if (!state || event.senderFrame !== contents.mainFrame) return;
    if (destination(event.senderFrame.url) !== 'internal' && !state.error) return;
    const window = BrowserWindow.fromWebContents(contents);
    const history = contents.navigationHistory;
    if (name === 'theme') themeDialog(window);
    else if (name === 'reload' || name === 'reload-hard') refresh(contents, name === 'reload-hard');
    else if (name === 'close') window.close();
    else if (name === 'back' && history.canGoBack()) history.goBack();
    else if (name === 'forward' && history.canGoForward()) history.goForward();
    else if (window === mainWindow && /^[1-4]$/.test(name)) {
        load(contents, assets.sections[Number(name) - 1]);
    }
});

if (!app.requestSingleInstanceLock()) {
    app.quit();
} else {
    app.on('second-instance', () => show(mainWindow));
    app.on('window-all-closed', () => app.quit());
    app.whenReady().then(async () => {
        const profile = session.defaultSession;
        profile.setUserAgent(profile.getUserAgent(), 'ru-RU,ru,en');
        profile.setPermissionCheckHandler((_contents, permission, origin) =>
            permission === 'fullscreen' && destination(origin) === 'internal');
        profile.setPermissionRequestHandler((contents, permission, callback, details) =>
            callback(permission === 'fullscreen' &&
                     destination(details.requestingUrl || contents.getURL()) === 'internal'));
        profile.webRequest.onCompleted({ urls: ['https://vk.com/*', 'https://*.vk.com/*',
            'https://vk.ru/*', 'https://*.vk.ru/*'] }, details => {
            const contents = details.webContents;
            if (details.resourceType === 'mainFrame' && details.statusCode >= 500 &&
                browsers.get(contents)?.retryURL === details.url) {
                errorPage(contents, 'Сервер ВК временно недоступен.');
            }
        });
        assets = await loadAssets();
        createWindow();
    }).catch(error => {
        dialog.showErrorBox('ВК Desktop', error.message);
        app.exit(1);
    });
}
