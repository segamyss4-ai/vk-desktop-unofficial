"""Run manually with a desktop session, installed dependencies and access to VK."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
import warnings
from pathlib import Path


@unittest.skipUnless(os.environ.get("VK_DESKTOP_GUI_TEST"), "Запустите test_gui.py отдельно с тестовым профилем")
class LiveClientTest(unittest.TestCase):
    def wait(self, check, description):
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            while self.loop.pending():
                self.loop.iteration(False)
            if check():
                return
            time.sleep(0.025)
        self.fail(description)

    def test_guest_session(self):
        warnings.filterwarnings("ignore", message=r".*asyncio.*[Pp]olicy.*deprecated", category=DeprecationWarning, module=r"gi\.events")
        from vk_desktop import (APP_ID, Browser, DEFAULT_ACCENT, Gdk, Gio, GLib, Gtk, HOME, SECTIONS,
                                WebKit, load_accent, make_webview)
        from vk_theme import theme_path

        self.loop = GLib.MainContext.default()
        app = Gtk.Application(application_id="local.vkdesktop.Test",
                              flags=Gio.ApplicationFlags.NON_UNIQUE)
        app.register(None)
        view = make_webview()
        window = Browser(app, view)
        self.addCleanup(window.destroy)
        window.show_all()

        def wait_page():
            self.wait(lambda: not view.is_loading() and window.stack.get_visible_child_name() == "web"
                      and bool(view.get_title()), "Страница ВК не загрузилась")

        def evaluate(script, read, world=None):
            # VK renders the form asynchronously after WebKit's FINISHED event.
            result = []
            def finished(web, operation, _):
                try:
                    result.append(read(web.evaluate_javascript_finish(operation)))
                except GLib.Error:
                    result.append(False)
            view.evaluate_javascript(script, -1, world, None, None, finished, None)
            self.wait(lambda: bool(result), "Нет ответа от страницы")
            return result[0]

        def visible_login():
            script = """Boolean(document.body?.innerText.match(/войти|вход|sign in/i)
                         && document.querySelector('button, input, iframe'))"""
            return evaluate(script, lambda value: value.to_boolean())

        def page_accent():
            value = evaluate(
                "getComputedStyle(document.body).getPropertyValue('--vkui--color_background_accent').trim()",
                lambda value: value.to_string())
            color = Gdk.RGBA()
            self.assertTrue(color.parse(value))
            return "#" + "".join(f"{round(channel * 255):02x}"
                                 for channel in (color.red, color.green, color.blue))

        def rendered_accents():
            return evaluate("""
                (() => {
                    const sample = document.createElement('span');
                    document.body.append(sample);
                    const tokens = ['color_icon_accent', 'color_text_link',
                                    'color_text_link_visited', 'color_stroke_accent',
                                    'vkontakte_color_tabbar_active_icon',
                                    'vkontakte_color_header_tab_active_indicator'];
                    const colors = tokens.map(token => {
                        sample.style.color = 'var(--vkui--' + token + ')';
                        return getComputedStyle(sample).color;
                    });
                    sample.remove();
                    return colors.join('|');
                })()
                """, lambda value: value.to_string()).split("|")

        window.navigate(HOME)
        wait_page()
        self.wait(visible_login, "Форма входа ВК не появилась")
        self.assertTrue(view.get_settings().get_enable_smooth_scrolling())
        self.assertTrue(evaluate("""
            (() => {
                const fixture = document.createElement('div');
                document.body.append(fixture);
                const button = fixture.appendChild(document.createElement('div'));
                button.dataset.testid = 'header-profile-menu-button';
                const original = 'https://sun1-1.vkuserphoto.ru/s/photo?cs=72x72';
                const equivalent = 'https://sun1-1.vkuserphoto.ru/s/photo?cs=240x240';
                function image(parent, url, width) {
                    const image = parent.appendChild(document.createElement('img'));
                    Object.defineProperties(image, {
                        complete: {value: true},
                        naturalWidth: {value: width},
                        currentSrc: {value: url},
                        src: {value: url, writable: true}
                    });
                    return image;
                }
                const avatar = image(button, original, 0);
                image(fixture, 'https://sun1-1.vkuserphoto.ru/s/different', 240);
                avatar.dispatchEvent(new Event('error'));
                const ignoredDifferentPhoto = avatar.src === original;
                const replacement = image(fixture, equivalent, 240);
                replacement.dispatchEvent(new Event('load'));
                const usedSamePhoto = avatar.src === equivalent;
                fixture.remove();
                return ignoredDifferentPhoto && usedSamePhoto;
            })()
            """, lambda value: value.to_boolean(), APP_ID))
        evaluate("""
            (() => {
                if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
                    document.documentElement.dataset.vkScrollTest = 'reduced';
                    return true;
                }
                const marker = document.createElement('div');
                marker.style.cssText = 'position:absolute;top:5000px;width:1px;height:1px';
                document.body.append(marker);
                let intermediate = false;
                scrollTo(0, 420);
                function frame() {
                    intermediate ||= scrollY > 0 && scrollY < 420;
                    if (scrollY >= 420) {
                        marker.remove();
                        document.documentElement.dataset.vkScrollTest = String(intermediate);
                    } else requestAnimationFrame(frame);
                }
                requestAnimationFrame(frame);
                return true;
            })()
            """, lambda value: value.to_boolean())
        self.wait(lambda: evaluate("document.documentElement.dataset.vkScrollTest || ''",
                                   lambda value: value.to_string()) in ("true", "reduced"),
                  "Прокрутка не прошла через промежуточные позиции")
        self.assertEqual(page_accent(), DEFAULT_ACCENT)
        lavender_accents = rendered_accents()
        self.assertEqual(lavender_accents[-1], "rgb(182, 157, 240)")
        self.assertEqual(len(set(lavender_accents[:-1])), 1)
        self.assertNotEqual(lavender_accents[0], lavender_accents[-1])
        menu = WebKit.ContextMenu()
        window.context_menu(view, menu, None, None)
        menu.get_items()[-1].get_gaction().activate(None)
        dialog = window.settings_dialog
        color = Gdk.RGBA()
        color.parse("#197356")
        dialog.set_rgba(color)
        dialog.response(Gtk.ResponseType.OK)
        self.assertIsNone(window.settings_dialog)
        self.assertEqual(load_accent(), "#197356")
        self.wait(lambda: page_accent() == "#197356", "Цвет страницы не обновился")
        self.assertTrue(all(previous != current for previous, current
                            in zip(lavender_accents, rendered_accents(), strict=True)))
        window.activate_action("theme", None)
        dialog = window.settings_dialog
        dialog.response(Gtk.ResponseType.APPLY)
        dialog.response(Gtk.ResponseType.OK)
        self.assertEqual(load_accent(), DEFAULT_ACCENT)
        self.wait(lambda: page_accent() == DEFAULT_ACCENT, "Лавандовый цвет не восстановился")
        self.assertEqual(rendered_accents(), lavender_accents)
        theme_path().write_text("arbitrary CSS", encoding="utf-8")
        self.assertEqual(load_accent(), DEFAULT_ACCENT)
        self.assertFalse(window.get_decorated())
        self.assertIsNone(window.get_titlebar())
        self.assertEqual(view.translate_coordinates(window, 0, 0), (0, 0))
        self.assertEqual(view.get_allocated_height(), window.get_allocated_height())
        window.activate_action("section-2", None)
        wait_page()
        self.assertTrue(view.can_go_back())
        window.activate_action("back", None)
        self.wait(view.can_go_forward, "Кнопка «Вперёд» недоступна")
        wait_page()
        window.activate_action("forward", None)
        wait_page()
        self.assertFalse(view.can_go_forward())

        manager = view.get_context().get_website_data_manager()
        manager.set_network_proxy_settings(WebKit.NetworkProxyMode.CUSTOM,
                                           WebKit.NetworkProxySettings.new("http://127.0.0.1:1", None))
        window.activate_action("section-3", None)
        self.wait(lambda: window.stack.get_visible_child_name() == "error", "Нет сообщения об обрыве сети")
        self.assertEqual(window.retry_uri, SECTIONS["Друзья"])
        manager.set_network_proxy_settings(WebKit.NetworkProxyMode.DEFAULT, None)
        window.retry.clicked()
        wait_page()
        self.wait(visible_login, "Форма не восстановилась после обрыва сети")
        view.terminate_web_process()
        self.wait(lambda: window.stack.get_visible_child_name() == "error", "Нет сообщения о сбое")
        window.retry.clicked()
        wait_page()
        self.wait(visible_login, "Форма не восстановилась после сбоя WebKit")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="vk-desktop-gui-") as temp:
        env = dict(os.environ, VK_DESKTOP_GUI_TEST="1")
        for name in ("DATA", "CACHE", "CONFIG"):
            env["XDG_" + name + "_HOME"] = str(Path(temp) / name.lower())
        # Keep the temporary profile until the GTK test process has exited.
        result = subprocess.run([sys.executable, "-m", "unittest", *sys.argv[1:],
                                 "test_gui.LiveClientTest"], cwd=Path(__file__).parent, env=env)
        sys.exit(result.returncode)
