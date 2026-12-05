"""Shared theme and avatar recovery for the desktop clients."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

APP_ID = "local.vkdesktop.Client"
SECTIONS = {
    "Лента": "https://vk.com/feed",
    "Сообщения": "https://vk.com/im",
    "Друзья": "https://vk.com/friends",
    "Сообщества": "https://vk.com/groups",
}
HOME = SECTIONS["Лента"]
DEFAULT_ACCENT = "#b69df0"
THEME_SITES = ["https://vk.com/*", "https://*.vk.com/*",
               "https://vk.ru/*", "https://*.vk.ru/*"]
LOGIN_SITES = ["https://id.vk.com/*", "https://id.vk.ru/*",
               "https://login.vk.com/*", "https://login.vk.ru/*"]


# VK sometimes serves one rendition of the profile photo while another returns 404.
AVATAR_RECOVERY = """
(() => {
    const selector = '[data-testid="header-profile-menu-button"] img';
    let failedAvatar = null;

    function photoURL(image) {
        try {
            const url = new URL(image.currentSrc || image.src);
            if (url.protocol === 'https:' &&
                /(^|\\.)(vkuserphoto\\.ru|userapi\\.com)$/.test(url.hostname)) return url;
        } catch { }
        return null;
    }

    function recover(avatar, candidate) {
        if (avatar === candidate || !avatar.isConnected || avatar.naturalWidth ||
            !candidate.complete || !candidate.naturalWidth) return false;
        const original = photoURL(avatar);
        const replacement = photoURL(candidate);
        if (!original || !replacement || original.origin !== replacement.origin ||
            original.pathname !== replacement.pathname || original.href === replacement.href) return false;
        failedAvatar = null;
        avatar.removeAttribute('srcset');
        avatar.src = replacement.href;
        return true;
    }

    document.addEventListener('error', event => {
        const image = event.target;
        if (!(image instanceof HTMLImageElement) || !image.matches(selector) ||
            !photoURL(image)) return;
        failedAvatar = image;
        for (const candidate of document.images) {
            if (recover(image, candidate)) break;
        }
    }, true);

    const currentAvatar = document.querySelector(selector);
    if (currentAvatar?.complete && !currentAvatar.naturalWidth) {
        currentAvatar.dispatchEvent(new Event('error'));
    }

    document.addEventListener('load', event => {
        if (!failedAvatar) return;
        if (event.target === failedAvatar || !failedAvatar.isConnected) {
            failedAvatar = null;
        } else if (event.target instanceof HTMLImageElement) {
            recover(failedAvatar, event.target);
        }
    }, true);
})();
"""


def theme_path():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "vk-desktop" / "accent"


def load_accent():
    try:
        value = theme_path().read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return DEFAULT_ACCENT
    return value.lower() if re.fullmatch(r"#[0-9a-fA-F]{6}", value) else DEFAULT_ACCENT


def save_accent(accent):
    if not re.fullmatch(r"#[0-9a-f]{6}", accent):
        raise ValueError("Invalid accent")
    path = theme_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=path.parent,
                                     delete_on_close=False) as temporary:
        temporary.write(accent + "\n")
        temporary.flush()
        os.replace(temporary.name, path)


def accent_foreground(accent):
    channels = [int(accent[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    luminance = sum(c * weight for c, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
    return "#000000" if luminance > 0.179 else "#ffffff"


def theme_css(accent):
    foreground = accent_foreground(accent)
    scrollbar_thumb = f"color-mix(in srgb, {accent} 52%, white)" if foreground == "#ffffff" else accent
    readable = f"color-mix(in srgb, {accent} 52%, var(--vkui--color_text_primary, currentColor))"
    colors = {}
    for name in ("color_background_accent", "color_background_accent_themed",
                 "color_background_accent_alternative", "color_background_accent_tint",
                 "color_accent_secondary", "vkontakte_color_header_tab_active_indicator"):
        colors[name] = accent
    for name in ("color_icon_accent", "color_icon_accent_themed", "color_text_accent",
                 "color_text_accent_themed", "color_text_link", "color_text_link_themed",
                 "color_text_link_tint", "color_text_link_in_primary", "color_text_link_in_secondary",
                 "color_text_link_visited", "color_stroke_accent", "color_stroke_accent_themed",
                 "vkontakte_color_panel_tab_active_text", "vkontakte_color_tabbar_active_icon"):
        colors[name] = readable
    declarations = []
    for name, value in colors.items():
        declarations.append(f"--vkui--{name}: {value} !important;")
        for state, strength in (("hover", 9), ("active", 16)):
            declarations.append(
                f"--vkui--{name}--{state}: color-mix(in srgb, {value}, "
                f"var(--vkui--color_text_primary, currentColor) {strength}%) !important;")
    tokens = "\n".join(declarations)

    return f"""
        @media (forced-colors: none) {{
            :root {{
                scrollbar-color: {scrollbar_thumb}
                    color-mix(in srgb, {accent} 15%, #19171f) !important;
            }}
        }}
        @media (prefers-reduced-motion: no-preference) {{
            html {{ scroll-behavior: smooth !important; }}
        }}
        :root, body, [class*="vkui--vkBase"], [class*="vkui--vkCom"] {{
            {tokens}
            --accent: {readable} !important;
            --text_link: {readable} !important;
            --link_alternate: {readable} !important;
            accent-color: {accent};
        }}
        body {{
            background-image: linear-gradient(color-mix(in srgb, {accent} 12%, transparent),
                                              transparent 480px) !important;
        }}
        .vkuiButton__modePrimary.vkuiButton__appearanceAccent {{
            background-color: {accent} !important;
            color: {foreground} !important;
        }}
        .vkuiButton__modePrimary.vkuiButton__appearanceAccent:hover {{
            background-color: var(--vkui--color_background_accent--hover) !important;
        }}
        .vkuiButton__modePrimary.vkuiButton__appearanceAccent:active {{
            background-color: var(--vkui--color_background_accent--active) !important;
        }}
        :focus-visible {{ outline-color: {readable} !important; }}
        a:hover {{ text-decoration-color: {readable} !important; }}
        ::selection {{ background-color: {accent}; color: {foreground}; }}
        """


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] != load_accent():
        save_accent(sys.argv[1])
    accent = load_accent()
    print(json.dumps({"accent": accent, "defaultAccent": DEFAULT_ACCENT,
                      "css": theme_css(accent), "avatarScript": AVATAR_RECOVERY,
                      "sections": list(SECTIONS.values())}))
