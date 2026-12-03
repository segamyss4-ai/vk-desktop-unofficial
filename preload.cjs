'use strict';

const { ipcRenderer } = require('electron');

window.addEventListener('click', event => {
    if (!event.isTrusted || event.defaultPrevented || event.button !== 0) return;
    const link = event.composedPath().find(node => node instanceof HTMLAnchorElement);
    if (!link || link.download || !/^https?:/.test(link.href)) return;
    const url = new URL(link.href);
    const vk = /(^|\.)vk\.(com|ru)$/.test(url.hostname);
    if (vk && url.protocol === 'https:' && !url.port && url.pathname !== '/away.php') return;
    event.preventDefault();
    ipcRenderer.send('open-external', link.href);
});

window.addEventListener('keydown', event => {
    if (!event.isTrusted || event.repeat || event.isComposing) return;
    let action;
    if (event.ctrlKey && !event.altKey && !event.metaKey) {
        if (event.code === 'KeyT' && event.shiftKey) action = 'theme';
        else if (event.code === 'KeyR') action = event.shiftKey ? 'reload-hard' : 'reload';
        else if (event.code === 'KeyW') action = 'close';
        else if (/^Digit[1-4]$/.test(event.code)) action = event.code.slice(-1);
    } else if (event.altKey && !event.ctrlKey && !event.shiftKey && !event.metaKey) {
        if (event.code === 'ArrowLeft') action = 'back';
        if (event.code === 'ArrowRight') action = 'forward';
    } else if (event.code === 'F5') {
        action = event.shiftKey ? 'reload-hard' : 'reload';
    }
    if (action) {
        event.preventDefault();
        event.stopImmediatePropagation();
        ipcRenderer.send('shortcut', action);
    }
}, { capture: true });
