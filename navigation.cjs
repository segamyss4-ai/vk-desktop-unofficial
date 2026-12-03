'use strict';

function destination(uri) {
    try {
        const url = new URL(uri);
        if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password ||
            /[\\\s\u0000-\u001f]/u.test(uri)) return 'blocked';
        const vk = /(^|\.)vk\.(com|ru)$/.test(url.hostname);
        return vk && url.protocol === 'https:' && !url.port && url.pathname !== '/away.php'
            ? 'internal' : 'external';
    } catch {
        return 'blocked';
    }
}

function themed(uri) {
    if (destination(uri) !== 'internal') return false;
    return !/^(?:id|login)\.vk\.(?:com|ru)$/.test(new URL(uri).hostname);
}

module.exports = { destination, themed };
