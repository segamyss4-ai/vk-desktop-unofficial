pkgname=vk-desktop
pkgver=0.1.0
pkgrel=9
pkgdesc='Unofficial VK desktop client using Electron'
arch=('any')
license=('0BSD')
depends=('electron44' 'python')
checkdepends=('desktop-file-utils' 'nodejs' 'python-gobject' 'gtk3' 'webkit2gtk-4.1')
optdepends=('python-gobject: WebKit fallback client' 'webkit2gtk-4.1: WebKit fallback client'
            'gst-plugins-good: media playback in the WebKit fallback')
source=('main.cjs' 'preload.cjs' 'navigation.cjs' 'vk-desktop.sh' 'vk_theme.py' 'vk_desktop.py'
        'local.vkdesktop.Client.desktop' 'local.vkdesktop.Client.png' 'LICENSE' 'test_client.py')
sha256sums=('a9cdc95a90dd498c4fa787d0dc8987ea59ce919e37db8245aa8ef44fc8fbd456'
            '66cdbdfc1897f5c091e58cfbf393efaa74361545ba8cb1edec2ff9afcd3b5616'
            'ae03eb9c875e9c0121235b1952de33ff88cbd82302f799bdd38f39c2130c74b4'
            '751bc5992e6282d6eb093ff3488625cfc3eb4e32a89ed238e646927c89f4f828'
            'de6daafff0f4a45b828334c43b01fb83456570afd8b669e1fa882cf0247076b2'
            'e11b1cfe2eb3d2f53dddc6c220df7e33c80bd28a86121b6ca98467eecf0532d3'
            '6b3fe2888e807b5c6492e75079c2d8a00a9ddb3b502a69ca7096ce6c535054f5'
            'e28d970727e67d87982677c72e1faf7e4601109f4f174b09d147c1e8c9371d16'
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
    install -Dm644 main.cjs preload.cjs navigation.cjs vk_theme.py local.vkdesktop.Client.png -t "$pkgdir/usr/lib/vk-desktop"
    ln -s ../lib/vk-desktop/vk_desktop.py "$pkgdir/usr/bin/vk-desktop-webkit"
    install -Dm644 local.vkdesktop.Client.desktop -t "$pkgdir/usr/share/applications"
    install -Dm644 local.vkdesktop.Client.png -t "$pkgdir/usr/share/icons/hicolor/512x512/apps"
    install -Dm644 LICENSE -t "$pkgdir/usr/share/licenses/$pkgname"
}
