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
