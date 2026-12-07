"""Sección de Spotify: experiencia nativa de exploración y reproducción integrada idéntica a Qobuz y TIDAL."""
from __future__ import annotations

import threading
from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from .. import i18n
from ..logger import get_logger
from ..streaming.qobuz_client import QobuzError
from ..streaming.spotify_client import DEFAULT_CLIENT_ID, DEFAULT_REDIRECT_URI, get_spotify_client
from .qobuz_view import QobuzView

log = get_logger("ui.spotify_view")


class SpotifyView(QobuzView):
    """
    Vista de Spotify nativa en MyFlac:
    - Búsqueda en catálogo de Spotify con autocompletado y retardo
    - Navegación por categorías: Novedades, Listas destacadas y Tus playlists
    - Cuadrícula de álbumes con carátulas en alta resolución
    - Despliegue de pistas con duración y reproducción bajo demanda al hacer doble clic
    """

    SERVICE = "spotify"
    BADGE = "Spotify"
    SUPPORTS_GENRES = False
    SUPPORTS_FAVORITE_WRITE = False
    CATEGORIES = (
        ("new-releases", "spotify.cat.new_releases"),
        ("featured", "spotify.cat.featured"),
    )

    def _make_client(self):
        return get_spotify_client()

    @staticmethod
    def _quality_str(_track) -> str:
        return "320 kbps"

    def set_playing_track(self, track, is_playing: bool, is_paused: bool):
        super().set_playing_track(track, is_playing, is_paused)

    def _open_login_dialog(self, _btn):
        dlg = (
            SpotifyAccountDialog(self.parent_window, self._on_auth_changed)
            if self.client.is_logged_in
            else SpotifyLoginDialog(self.parent_window, self._on_auth_changed)
        )
        dlg.present()

    def _open_manual_token_dialog(self, _btn):
        SpotifyLoginDialog(self.parent_window, self._on_auth_changed).present()


class SpotifyLoginDialog(Adw.PreferencesWindow):
    """
    Diálogo para conectar la cuenta de Spotify:
    - Inicio de sesión con 1 clic en el navegador web oficial (OAuth 2.0 PKCE)
    - Opcional: introducción directa de usuario y contraseña o credenciales personalizadas
    """

    def __init__(self, parent=None, on_auth_changed: Callable[[], None] | None = None):
        super().__init__()
        self.client = get_spotify_client()
        self.on_auth_changed = on_auth_changed
        self.set_title(i18n.t("spotify.dialog.title"))
        self.set_default_size(540, 560)
        self.set_modal(True)
        if parent:
            self.set_transient_for(parent)

        page = Adw.PreferencesPage()
        self.add(page)

        help_group = Adw.PreferencesGroup()
        help_row = Adw.ActionRow(
            title=i18n.t("service.setup_guide_row_title", service="Spotify"),
            subtitle=i18n.t("service.setup_guide_row_sub"),
        )
        help_row.set_icon_name("help-browser-symbolic")
        help_row.set_activatable(True)
        help_row.add_suffix(Gtk.Image.new_from_icon_name("adw-external-link-symbolic"))
        help_row.connect("activated", lambda *_: i18n.open_service_guide("spotify", self))
        help_group.add(help_row)
        page.add(help_group)

        # 1. Grupo principal: Conexión OAuth con navegador
        login_group = Adw.PreferencesGroup()
        login_group.set_title(i18n.t("spotify.dialog.login_group"))
        login_group.set_description(i18n.t("spotify.dialog.login_help"))
        page.add(login_group)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(8)
        box.set_margin_bottom(8)

        self.btn_login = Gtk.Button(label=i18n.t("spotify.dialog.login_btn"))
        self.btn_login.add_css_class("suggested-action")
        self.btn_login.add_css_class("pill")
        self.btn_login.set_halign(Gtk.Align.CENTER)
        self.btn_login.connect("clicked", self._on_oauth_clicked)
        box.append(self.btn_login)

        self.spinner = Gtk.Spinner()
        self.spinner.set_visible(False)
        box.append(self.spinner)

        self.feedback = Gtk.Label(label="")
        self.feedback.set_wrap(True)
        self.feedback.add_css_class("dim-label")
        box.append(self.feedback)
        login_group.add(box)

        # 2. Grupo alternativo: Usuario y contraseña directos
        user_group = Adw.PreferencesGroup()
        user_group.set_title(i18n.t("spotify.dialog.user_pass_group"))
        page.add(user_group)

        self.user_row = Adw.EntryRow(title=i18n.t("spotify.dialog.username"))
        self.user_row.set_text(self.client.username)
        user_group.add(self.user_row)

        self.pass_row = Adw.PasswordEntryRow(title=i18n.t("spotify.dialog.password"))
        self.pass_row.set_text(self.client.password)
        user_group.add(self.pass_row)

        btn_save_user = Gtk.Button(label=i18n.t("spotify.dialog.save_credentials_btn"))
        btn_save_user.add_css_class("pill")
        btn_save_user.set_halign(Gtk.Align.CENTER)
        btn_save_user.connect("clicked", self._on_save_user_clicked)

        user_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        user_box.set_margin_top(8)
        user_box.append(btn_save_user)
        user_group.add(user_box)

        # 3. Opcional: configuración avanzada de app de desarrollador
        app_group = Adw.PreferencesGroup()
        page.add(app_group)

        expander = Adw.ExpanderRow(
            title=i18n.t("spotify.dialog.app_group"),
            subtitle=i18n.t("spotify.dialog.app_help", redirect=DEFAULT_REDIRECT_URI),
        )
        app_group.add(expander)

        custom = self.client.client_id != DEFAULT_CLIENT_ID
        self.client_id_row = Adw.EntryRow(title=i18n.t("spotify.dialog.client_id"))
        self.client_id_row.set_text(self.client.client_id if custom else "")
        expander.add_row(self.client_id_row)

        self.client_secret_row = Adw.PasswordEntryRow(title=i18n.t("spotify.dialog.client_secret"))
        self.client_secret_row.set_text(self.client.client_secret)
        expander.add_row(self.client_secret_row)

        self.redirect_row = Adw.EntryRow(title=i18n.t("spotify.dialog.redirect_uri"))
        self.redirect_row.set_text(self.client.redirect_uri or DEFAULT_REDIRECT_URI)
        expander.add_row(self.redirect_row)
        expander.set_expanded(custom)

    def _open_url(self, url: str):
        def launch():
            Gtk.UriLauncher.new(url).launch(self, None, None)
            return False

        GLib.idle_add(launch)

    def _on_oauth_clicked(self, _btn):
        self.client.set_app_credentials(
            self.client_id_row.get_text(),
            self.client_secret_row.get_text(),
            self.redirect_row.get_text(),
        )
        self.btn_login.set_sensitive(False)
        self.spinner.set_visible(True)
        self.spinner.start()
        self.feedback.set_text(i18n.t("spotify.dialog.waiting_browser"))

        def worker():
            try:
                self.client.login_interactive(self._open_url)
                error = ""
            except Exception as e:
                log.exception("Error en inicio de sesión OAuth Spotify: %s", e)
                error = str(e)
            GLib.idle_add(lambda: (self._on_done(error), False)[1])

        threading.Thread(target=worker, daemon=True, name="spotify-oauth").start()

    def _on_save_user_clicked(self, _btn):
        u = self.user_row.get_text().strip()
        p = self.pass_row.get_text().strip()
        if not u or not p:
            self.feedback.set_text("Introduce usuario y contraseña")
            return
        self.client.set_user_credentials(u, p)
        self.feedback.set_text(i18n.t("spotify.dialog.credentials_saved"))
        if self.on_auth_changed:
            self.on_auth_changed()
        GLib.timeout_add(600, lambda: (self.close(), False)[1])

    def _on_done(self, error: str):
        self.spinner.stop()
        self.spinner.set_visible(False)
        self.btn_login.set_sensitive(True)
        if error:
            self.feedback.set_text(error)
            return
        self.feedback.set_text(
            i18n.t("qobuz.dialog.login_success", name=self.client.user_display_name or "Spotify")
        )
        if self.on_auth_changed:
            self.on_auth_changed()
        GLib.timeout_add(800, lambda: (self.close(), False)[1])


class SpotifyAccountDialog(Adw.PreferencesWindow):
    """Cuenta de Spotify conectada y desconexión."""

    def __init__(self, parent=None, on_auth_changed: Callable[[], None] | None = None):
        super().__init__()
        self.client = get_spotify_client()
        self.on_auth_changed = on_auth_changed
        self.set_title(i18n.t("spotify.dialog.account_title"))
        self.set_default_size(460, 340)
        self.set_modal(True)
        if parent:
            self.set_transient_for(parent)

        page = Adw.PreferencesPage()
        self.add(page)

        group = Adw.PreferencesGroup()
        group.set_title(i18n.t("spotify.dialog.status_group"))
        page.add(group)

        name_row = Adw.ActionRow()
        name_row.set_title(i18n.t("spotify.dialog.username"))
        name_row.set_subtitle(self.client.user_display_name or self.client.username or i18n.t("spotify.dialog.user_fallback"))
        group.add(name_row)

        sub_row = Adw.ActionRow()
        sub_row.set_title(i18n.t("qobuz.dialog.subscription_type"))
        sub_row.set_subtitle(self.client.subscription_label or "Spotify Premium")
        group.add(sub_row)

        guide_row = Adw.ActionRow(
            title=i18n.t("service.setup_guide_row_title", service="Spotify"),
            subtitle=i18n.t("service.setup_guide_row_sub"),
        )
        guide_row.set_icon_name("help-browser-symbolic")
        guide_row.set_activatable(True)
        guide_row.add_suffix(Gtk.Image.new_from_icon_name("adw-external-link-symbolic"))
        guide_row.connect("activated", lambda *_: i18n.open_service_guide("spotify", self))
        group.add(guide_row)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        btn_box.set_margin_top(16)
        btn_logout = Gtk.Button(label=i18n.t("spotify.dialog.logout_btn"))
        btn_logout.add_css_class("destructive-action")
        btn_logout.add_css_class("pill")
        btn_logout.set_halign(Gtk.Align.CENTER)
        btn_logout.connect("clicked", self._on_logout_clicked)
        btn_box.append(btn_logout)
        group.add(btn_box)

    def _on_logout_clicked(self, _btn):
        self.client.logout()
        if self.on_auth_changed:
            self.on_auth_changed()
        self.close()
