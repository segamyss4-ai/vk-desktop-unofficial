pkgname=vk-desktop
pkgver=0.1.0
pkgrel=8
pkgdesc='Unofficial VK desktop client using Electron'
arch=('any')
license=('0BSD')
depends=('electron44' 'python')
checkdepends=('desktop-file-utils' 'nodejs' 'python-gobject' 'gtk3' 'webkit2gtk-4.1')
optdepends=('python-gobject: WebKit fallback client' 'webkit2gtk-4.1: WebKit fallback client'
            'gst-plugins-good: media playback in the WebKit fallback')
source=('main.cjs' 'preload.cjs' 'navigation.cjs' 'vk-desktop.sh' 'vk_theme.py' 'vk_desktop.py'
        'local.vkdesktop.Client.desktop' 'LICENSE' 'test_client.py')
sha256sums=('f0fa0128fe9f34ac08e7378f4bda232518259f779869e611ba6762d784ea079a'
            '9dd35c9c1772e9cd5f73fa0c8a07724cb16c61d8bf7ee7fef681a045a9117e50'
            'ae03eb9c875e9c0121235b1952de33ff88cbd82302f799bdd38f39c2130c74b4'
            '751bc5992e6282d6eb093ff3488625cfc3eb4e32a89ed238e646927c89f4f828'
            '47699f255797702eb6a5c5d960b80adf4e339817a09a047d15c86d938fedd598'
            'b959d6b039cafd534a49fd6307a1ddd2e7e5ba1b8379707da2523bb463c39ecd'
            '282960d32eb46ec45f2f491bf58ecdec15313ac35b118c6e2f0c27d7d1afc197'
            '2b886bfac9bf7b24d5eaca6437abccfd1d31068ed6d1c06abda74ebf1e55d51a'
            'd33f2ee11fa459e5aaec77292e9f60ec32ecd84f7cde4985007a7c5b1334773c')

check() {
    cd "$srcdir"
    node --check main.cjs
    node --check preload.cjs
    node - <<'JS'
const assert = require('node:assert/strict');
const { destination, themed } = require('./navigation.cjs');
assert.equal(destination('https://vk.ru/feed'), 'internal');
assert.equal(destination('https://m.vk.com/mail'), 'internal');
assert.equal(destination('https://vk.com@evil.example/'), 'blocked');
assert.equal(destination('https://vk.com.evil.example/'), 'external');
assert.equal(destination('https://vk.com/away.php'), 'external');
assert.equal(destination('http://vk.com/'), 'external');
assert.equal(destination('file:///etc/hosts'), 'blocked');
assert.equal(themed('https://id.vk.com/auth'), false);
assert.equal(themed('https://vk.ru/feed'), true);
JS
    python -m unittest -v test_client
    desktop-file-validate local.vkdesktop.Client.desktop
}

package() {
    cd "$srcdir"
    install -Dm755 vk-desktop.sh "$pkgdir/usr/bin/vk-desktop"
    install -Dm755 vk_desktop.py "$pkgdir/usr/lib/vk-desktop/vk_desktop.py"
    install -Dm644 main.cjs preload.cjs navigation.cjs vk_theme.py -t "$pkgdir/usr/lib/vk-desktop"
    ln -s ../lib/vk-desktop/vk_desktop.py "$pkgdir/usr/bin/vk-desktop-webkit"
    install -Dm644 local.vkdesktop.Client.desktop -t "$pkgdir/usr/share/applications"
    install -Dm644 LICENSE -t "$pkgdir/usr/share/licenses/$pkgname"
}
