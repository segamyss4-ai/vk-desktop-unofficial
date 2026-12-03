#!/usr/bin/python3
import sys
from pathlib import Path
from urllib.parse import urlsplit

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, Gio, GLib, Gtk, WebKit2 as WebKit

from vk_theme import (APP_ID, AVATAR_RECOVERY, DEFAULT_ACCENT, HOME, LOGIN_SITES,
                      SECTIONS, THEME_SITES, load_accent, save_accent, theme_css)

def theme_stylesheet(accent):
    return WebKit.UserStyleSheet.new(theme_css(accent), WebKit.UserContentInjectedFrames.TOP_FRAME,
                                    WebKit.UserStyleLevel.USER, THEME_SITES, LOGIN_SITES)



def destination(uri):
    """Classify a navigation before handing it to WebKit or the desktop."""
    try:
        parts = urlsplit(uri)
        host = parts.hostname or ""
        port = parts.port
    except ValueError:
        return "blocked"
    if (parts.scheme not in ("http", "https") or not host or
            parts.username is not None or parts.password is not None or
            any(char.isspace() or ord(char) < 32 or char == "\\" for char in uri)):
        return "blocked"
    trusted = any(host == root or host.endswith("." + root) for root in ("vk.com", "vk.ru"))
    if trusted and parts.scheme == "https" and port in (None, 443):
        return "external" if parts.path == "/away.php" else "internal"
    return "external"


def make_webview():
    data = Path(GLib.get_user_data_dir()) / "vk-desktop"
    cache = Path(GLib.get_user_cache_dir()) / "vk-desktop"
    for folder in (data, cache):
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    manager = WebKit.WebsiteDataManager(base_data_directory=str(data),
                                        base_cache_directory=str(cache))
    manager.get_cookie_manager().set_persistent_storage(
        str(data / "cookies.sqlite"), WebKit.CookiePersistentStorage.SQLITE)
    context = WebKit.WebContext.new_with_website_data_manager(manager)
    context.set_sandbox_enabled(True)
    context.set_preferred_languages(["ru", "en"])
    context.set_cache_model(WebKit.CacheModel.DOCUMENT_BROWSER)
    view = WebKit.WebView.new_with_context(context)
    view.get_settings().set_media_playback_requires_user_gesture(True)
    return view


class Browser(Gtk.ApplicationWindow):
    def __init__(self, app, view, parent=None):
        super().__init__(application=app, title="ВК Desktop", default_width=1080, default_height=760)
        self.set_icon_name("system-users")
        self.view = view
        view.get_settings().set_enable_smooth_scrolling(True)
        view.get_user_content_manager().add_script(WebKit.UserScript.new_for_world(
            AVATAR_RECOVERY, WebKit.UserContentInjectedFrames.TOP_FRAME,
            WebKit.UserScriptInjectionTime.START, APP_ID, THEME_SITES, LOGIN_SITES))
        self.retry_uri = HOME
        self.accent = load_accent()
        self.stylesheet = None
        self.settings_dialog = None
        self.apply_accent(self.accent)
        self.set_decorated(False)
        if parent:
            self.set_transient_for(parent)
            self.set_destroy_with_parent(True)

        self.stack = Gtk.Stack()
        self.add(self.stack)
        self.stack.add_named(view, "web")
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                        halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        panel.add(Gtk.Image.new_from_icon_name("dialog-information-symbolic", Gtk.IconSize.DIALOG))
        self.message = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER)
        panel.add(self.message)
        self.retry = Gtk.Button(label="Повторить", halign=Gtk.Align.CENTER)
        self.retry.connect("clicked", lambda _: self.refresh())
        panel.add(self.retry)
        self.stack.add_named(panel, "error")

        for name, callback in (("decide-policy", self.policy), ("load-changed", self.loaded),
                               ("load-failed", self.failed), ("create", self.popup),
                               ("web-process-terminated", self.terminated)):
            view.connect(name, callback)
        view.connect("context-menu", self.context_menu)
        view.connect("close", lambda *_: self.close() if parent else None)
        actions = {"refresh": self.refresh, "back": view.go_back,
                   "forward": view.go_forward, "close": self.close,
                   "theme": self.show_theme_dialog}
        if parent is None:
            for index, uri in enumerate(SECTIONS.values(), 1):
                actions[f"section-{index}"] = lambda url=uri: self.navigate(url)
        for name, callback in actions.items():
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda *_, run=callback: run())
            self.add_action(action)

    def apply_accent(self, accent):
        manager = self.view.get_user_content_manager()
        if self.stylesheet is not None:
            manager.remove_style_sheet(self.stylesheet)
        self.stylesheet = theme_stylesheet(accent)
        manager.add_style_sheet(self.stylesheet)
        self.accent = accent

    def context_menu(self, view, menu, event, hit):
        if menu.get_n_items():
            menu.append(WebKit.ContextMenuItem.new_separator())
        menu.append(WebKit.ContextMenuItem.new_from_gaction(
            self.lookup_action("theme"), "Цвет темы…", None))
        return False

    def show_theme_dialog(self):
        if self.settings_dialog is not None:
            self.settings_dialog.present()
            return
        dialog = Gtk.ColorChooserDialog(title="Цвет темы ВК Desktop", transient_for=self,
                                        modal=True, destroy_with_parent=True, use_alpha=False)
        self.settings_dialog = dialog
        dialog.connect("destroy", lambda *_: setattr(self, "settings_dialog", None))
        color = Gdk.RGBA()
        color.parse(self.accent)
        dialog.set_rgba(color)
        reset = dialog.add_button("Лавандовый", Gtk.ResponseType.APPLY)
        reset.set_tooltip_text("Выбрать цвет по умолчанию")
        dialog.connect("response", self.theme_response)
        dialog.show()

    def theme_response(self, dialog, response):
        if response == Gtk.ResponseType.APPLY:
            color = Gdk.RGBA()
            color.parse(DEFAULT_ACCENT)
            dialog.set_rgba(color)
            return
        if response == Gtk.ResponseType.OK:
            color = dialog.get_rgba()
            accent = "#" + "".join(f"{round(channel * 255):02x}"
                                    for channel in (color.red, color.green, color.blue))
            try:
                save_accent(accent)
            except OSError:
                error = Gtk.MessageDialog(transient_for=dialog, modal=True, destroy_with_parent=True,
                                          buttons=Gtk.ButtonsType.CLOSE, text="Не удалось сохранить цвет")
                error.connect("response", lambda widget, _: widget.destroy())
                error.show()
                return
            for window in self.get_application().get_windows():
                if isinstance(window, Browser):
                    window.apply_accent(accent)
        dialog.destroy()

    def navigate(self, uri):
        self.retry_uri = uri
        self.stack.set_visible_child_name("web")
        self.view.load_uri(uri)

    def refresh(self):
        if self.stack.get_visible_child_name() == "error":
            self.navigate(self.retry_uri)
        else:
            self.view.reload()

    def loaded(self, view, event):
        if event == WebKit.LoadEvent.STARTED:
            self.stack.set_visible_child_name("web")
        elif event == WebKit.LoadEvent.COMMITTED:
            uri = view.get_uri() or ""
            if destination(uri) == "internal":
                self.retry_uri = uri

    def show_failure(self, message, uri):
        if uri and destination(uri) == "internal":
            self.retry_uri = uri
        self.message.set_text(message)
        self.stack.set_visible_child_name("error")

    def failed(self, view, event, uri, error):
        if (error.matches(WebKit.network_error_quark(), WebKit.NetworkError.CANCELLED) or
                error.matches(WebKit.policy_error_quark(),
                              WebKit.PolicyError.FRAME_LOAD_INTERRUPTED_BY_POLICY_CHANGE)):
            return True
        self.show_failure("Не удалось открыть ВК. Проверьте подключение и повторите попытку.", uri)
        return True

    def terminated(self, view, reason):
        self.show_failure("Страница ВК остановилась. Её можно открыть заново.", view.get_uri())

    def open_external(self, uri):
        try:
            Gtk.show_uri_on_window(self, uri, Gtk.get_current_event_time())
        except GLib.Error:
            dialog = Gtk.MessageDialog(transient_for=self, destroy_with_parent=True,
                                       buttons=Gtk.ButtonsType.CLOSE, text="Не удалось открыть браузер")
            dialog.connect("response", lambda widget, _: widget.destroy())
            dialog.show()

    def policy(self, view, decision, kind):
        if kind == WebKit.PolicyDecisionType.RESPONSE:
            if decision.is_main_frame_main_resource() and decision.get_response().get_status_code() >= 500:
                decision.ignore()
                self.show_failure("Сервер ВК временно недоступен.", decision.get_response().get_uri())
                return True
            return False
        action = decision.get_navigation_action()
        uri = action.get_request().get_uri()
        if uri == "about:blank":
            return False
        target = destination(uri)
        if target == "internal":
            return False
        decision.ignore()
        if target == "external" and action.is_user_gesture():
            self.open_external(uri)
        return True

    def popup(self, view, action):
        if not action.is_user_gesture():
            return None
        uri = action.get_request().get_uri()
        if uri and uri != "about:blank" and destination(uri) != "internal":
            if destination(uri) == "external":
                self.open_external(uri)
            return None
        child = WebKit.WebView(related_view=view, user_content_manager=WebKit.UserContentManager())
        window = Browser(self.get_application(), child, self)
        child.connect("ready-to-show", lambda *_: window.show_all())
        return child


class Client(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.window = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        shortcuts = {"refresh": ["<Primary>r", "F5"], "back": ["<Alt>Left"],
                     "forward": ["<Alt>Right"], "close": ["<Primary>w"],
                     "theme": ["<Primary><Shift>t"]}
        for index in range(1, len(SECTIONS) + 1):
            shortcuts[f"section-{index}"] = [f"<Primary>{index}"]
        for action, accelerators in shortcuts.items():
            self.set_accels_for_action("win." + action, accelerators)

    def do_activate(self):
        if self.window is None:
            self.window = Browser(self, make_webview())
            self.window.connect("destroy", self.window_closed)
            self.window.show_all()
            self.window.navigate(HOME)
        self.window.present()

    def window_closed(self, *_):
        self.window = None


if __name__ == "__main__":
    GLib.set_application_name("ВК Desktop")
    GLib.set_prgname(APP_ID)
    sys.exit(Client().run(sys.argv))
