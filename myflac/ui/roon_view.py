"""Vista de Roon Server y configuración del receptor Bit-Perfect Roon Bridge en MyFlac."""
from __future__ import annotations

import threading
from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk, Pango

from .. import i18n
from ..logger import get_logger
from ..streaming.qobuz_client import QobuzAlbum, QobuzArtist, QobuzError, QobuzTrack
from ..streaming.roon_client import RoonServerInfo, discover_roon_servers, get_roon_client
from .qobuz_view import QobuzView

log = get_logger("ui.roon_view")


class RoonView(QobuzView):
    """
    Vista integrada de Roon en MyFlac:
    - Exploración directa de Álbumes, Playlists, Artistas, Géneros y Live Radio del Roon Core
    - Búsqueda integrada en toda la biblioteca de Roon (local + Qobuz/TIDAL vinculados en Roon)
    - Reproducción bajo demanda hacia el receptor Roon Bridge interno («MyFlac») y el AudioEngine
    """

    SERVICE = "roon"
    BADGE = "ROON"
    SUPPORTS_GENRES = False
    SUPPORTS_FAVORITE_WRITE = False
    HAS_SECTIONS = False
    BASE_CATEGORIES = (
        ("albums", "roon.cat.albums"),
        ("artists", "qobuz.lib.artists"),
        ("tracks", "qobuz.lib.tracks"),
        ("playlists", "roon.cat.playlists"),
        ("radio", "roon.cat.radio"),
    )
    CATEGORIES = BASE_CATEGORIES

    def __init__(self, *args, **kwargs):
        self._was_logged_in = False
        self._search_token = 0
        self._search_debounce_id: int | None = None
        self._connected_roon_services: set[str] = set()
        self._last_roon_nav_id: str = ""
        self.CATEGORIES = self.BASE_CATEGORIES
        super().__init__(*args, **kwargs)
        self.client.add_status_listener(self._on_roon_status_changed)
        self._refresh_bridge_banner()
        if self.client.is_logged_in:
            self._refresh_connected_services_async()

    def _make_client(self):
        return get_roon_client()

    def _build_ui(self):
        super()._build_ui()
        self.search_entry.set_size_request(280, -1)
        self.search_entry.connect("search-changed", self._on_search_text_changed)
        # Banner informativo cuando falta activar el endpoint Squeezebox «MyFlac» en Roon -> Ajustes -> Audio
        self.zone_banner = Adw.Banner()
        self.zone_banner.set_title(i18n.t("roon.banner.enable_audio", name=self.client.player_name or "MyFlac"))
        self.zone_banner.set_button_label(i18n.t("roon.banner.configure_btn"))
        self.zone_banner.connect("button-clicked", self._open_login_dialog)
        self.zone_banner.set_revealed(False)
        self.insert_child_after(self.zone_banner, self.get_first_child())

    def _refresh_connected_services_async(self):
        def worker():
            svcs = self.client.get_connected_services()

            def apply():
                if svcs == self._connected_roon_services:
                    return False
                self._connected_roon_services = svcs
                cats = list(self.BASE_CATEGORIES)
                insert_at = 3
                if "qobuz" in svcs:
                    cats.insert(insert_at, ("qobuz", "roon.cat.qobuz"))
                    insert_at += 1
                if "tidal" in svcs:
                    cats.insert(insert_at, ("tidal", "roon.cat.tidal"))
                self.CATEGORIES = tuple(cats)
                curr_key = self.current_category
                self._populate_categories()
                for idx, (k, _) in enumerate(self.CATEGORIES):
                    if k == curr_key:
                        self.cat_dropdown.set_selected(idx)
                        break
                return False

            GLib.idle_add(apply)

        threading.Thread(target=worker, daemon=True, name="roon-detect-services").start()

    def refresh_catalog(self):
        if not self.client.is_logged_in:
            self._set_loading(False)
            self._clear_albums_list()
            self._render_album_detail(None)
            return
        cat = self.current_category
        if cat in ("artists", "tracks"):
            self._set_loading(True)
            load = self.client.get_favorite_artists if cat == "artists" else self.client.get_favorite_tracks
            show = self._on_artists_loaded if cat == "artists" else self._on_tracks_loaded

            def worker():
                items = load()
                GLib.idle_add(lambda: (self.current_category == cat and show(items), False)[-1])

            threading.Thread(target=worker, daemon=True, name=f"roon-cat-{cat}").start()
            return
        super().refresh_catalog()

    def _cancel_search_debounce(self):
        if self._search_debounce_id is not None:
            GLib.source_remove(self._search_debounce_id)
            self._search_debounce_id = None

    def _on_search_text_changed(self, entry: Gtk.SearchEntry):
        self._cancel_search_debounce()
        q = entry.get_text().strip()
        if not q:
            self._search_token += 1
            self.refresh_catalog()
            return
        if len(q) < 2:
            return

        def fire():
            self._search_debounce_id = None
            cur = self.search_entry.get_text().strip()
            if cur:
                self._start_search(cur)
            return False

        self._search_debounce_id = GLib.timeout_add(650, fire)

    def _on_search_activate(self, entry):
        self._cancel_search_debounce()
        self._preserve_restored_detail = False
        q = entry.get_text().strip()
        if q:
            self._start_search(q)
        else:
            self._search_token += 1
            self.refresh_catalog()

    def _start_search(self, query: str):
        if not self.client.is_logged_in:
            return
        self._preserve_restored_detail = False
        self._search_token += 1
        token = self._search_token
        self._set_loading(True)

        def worker():
            artists, albums, tracks = self.client.search_all(
                query,
                is_cancelled=lambda: token != self._search_token,
            )

            def apply():
                if token != self._search_token:
                    return False
                self._on_roon_search_loaded(artists, albums, tracks)
                return False

            GLib.idle_add(apply)

        threading.Thread(target=worker, daemon=True, name="roon-search").start()

    def _on_roon_search_loaded(
        self,
        artists: list[QobuzArtist],
        albums: list[QobuzAlbum],
        tracks: list[QobuzTrack],
    ):
        self._set_loading(False)
        self.current_albums = albums
        self.favorite_tracks = tracks
        self._clear_albums_list()

        if not artists and not albums and not tracks:
            self._show_empty()
            return

        first_selectable: Gtk.ListBoxRow | None = None
        if artists:
            self.albums_listbox.append(self._section_header(self._t("qobuz.search.artists")))
            for artist in artists:
                r = self._create_artist_row(artist)
                if first_selectable is None:
                    first_selectable = r
                self.albums_listbox.append(r)

        if albums:
            self.albums_listbox.append(self._section_header(self._t("qobuz.search.albums")))
            for album in albums:
                r = self._create_album_row(album)
                if first_selectable is None:
                    first_selectable = r
                self.albums_listbox.append(r)

        if tracks:
            self.albums_listbox.append(self._section_header(i18n.t("roon.search.tracks")))
            for track in tracks:
                r = self._create_fav_track_row(track)
                if first_selectable is None:
                    first_selectable = r
                self.albums_listbox.append(r)

        if first_selectable is not None:
            self.albums_listbox.select_row(first_selectable)

    def refresh_i18n(self):
        self._on_language_changed(i18n.get_language())
        if hasattr(self, "zone_banner"):
            self.zone_banner.set_title(i18n.t("roon.banner.enable_audio", name=self.client.player_name or "MyFlac"))
            self.zone_banner.set_button_label(i18n.t("roon.banner.configure_btn"))

    def _on_roon_status_changed(self):
        now_logged = self.client.is_logged_in
        self._refresh_bridge_banner()
        if now_logged and not self._was_logged_in:
            self._was_logged_in = True
            self._update_auth_ui()
            self._refresh_connected_services_async()
            self._try_apply_pending_restore()
            if not self.current_albums and not self.search_entry.get_text().strip():
                self.refresh_catalog()
        elif not now_logged and self._was_logged_in:
            # No vaciar la vista abierta si solo es una reconexión breve con token guardado
            if not self.client.token:
                self._was_logged_in = False
                self._update_auth_ui()

    def _refresh_bridge_banner(self):
        if not hasattr(self, "zone_banner"):
            return
        needs_zone = self.client.is_logged_in and (self.client.get_myflac_zone() is None)
        self.zone_banner.set_title(i18n.t("roon.banner.enable_audio", name=self.client.player_name or "MyFlac"))
        self.zone_banner.set_revealed(needs_zone)

    @staticmethod
    def _quality_str(_track: QobuzTrack) -> str:
        return "Lossless"

    @staticmethod
    def _hide_zero_duration(row: Gtk.ListBoxRow):
        box = row.get_child()
        if isinstance(box, Gtk.Box):
            child = box.get_first_child()
            while child is not None:
                nxt = child.get_next_sibling()
                if isinstance(child, Gtk.Label) and child.get_label() == "0:00":
                    child.set_visible(False)
                child = nxt

    def _create_track_row(self, track: QobuzTrack, album: QobuzAlbum) -> Gtk.ListBoxRow:
        row = super()._create_track_row(track, album)
        if track.duration <= 0:
            self._hide_zero_duration(row)
        return row

    def _create_fav_track_row(self, track: QobuzTrack) -> Gtk.ListBoxRow:
        row = super()._create_fav_track_row(track)
        if track.duration <= 0:
            self._hide_zero_duration(row)
        return row

    def _show_track_album(self, track: QobuzTrack):
        if track.album_id:
            super()._show_track_album(track)
            return
        # Para pistas sueltas de búsqueda o de Biblioteca -> Canciones en Roon, mostrar ficha directa
        self.selected_album = None
        self._detail_token += 1
        self._clear_detail()

        head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=20)
        head.append(self._thumb(track.cover_url, 150))

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        info.set_valign(Gtk.Align.CENTER)
        info.set_hexpand(True)

        title_lbl = Gtk.Label(label=track.title)
        title_lbl.add_css_class("title-2")
        title_lbl.set_wrap(True)
        title_lbl.set_halign(Gtk.Align.START)
        title_lbl.set_xalign(0.0)
        info.append(title_lbl)

        artist_lbl = Gtk.Label(label=track.artist)
        artist_lbl.add_css_class("title-4")
        artist_lbl.add_css_class("dim-label")
        artist_lbl.set_wrap(True)
        artist_lbl.set_halign(Gtk.Align.START)
        artist_lbl.set_xalign(0.0)
        info.append(artist_lbl)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btns.set_margin_top(6)

        btn_play = Gtk.Button()
        btn_play.add_css_class("suggested-action")
        btn_play.add_css_class("pill")
        pc = Adw.ButtonContent(icon_name="media-playback-start-symbolic", label=i18n.t("context.play_now"))
        btn_play.set_child(pc)
        btn_play.connect("clicked", lambda *_: self._dispatch_roon_play(str(track.id), mode="play_now"))
        btns.append(btn_play)

        btn_queue = Gtk.Button()
        btn_queue.add_css_class("pill")
        qc = Adw.ButtonContent(icon_name="list-add-symbolic", label=i18n.t("context.add_queue"))
        btn_queue.set_child(qc)
        btn_queue.connect("clicked", lambda *_: self._queue_track(track))
        btns.append(btn_queue)

        info.append(btns)
        head.append(info)
        self.detail_container.append(head)

    def set_playing_track(self, track, is_playing: bool, is_paused: bool):
        super().set_playing_track(track, is_playing, is_paused)

    def _open_login_dialog(self, *_args):
        RoonConnectDialog(self.parent_window, self._on_auth_changed).present()

    def _open_manual_token_dialog(self, *_args):
        RoonConnectDialog(self.parent_window, self._on_auth_changed).present()

    # -------------------------------------------------------------------------
    # Acciones de reproducción enviadas al servidor Roon hacia la zona MyFlac
    # -------------------------------------------------------------------------
    def _dispatch_roon_play(self, nav_id: str, mode: str = "play_now", label: str = ""):
        if mode in ("play_now", "play_from_here") and nav_id:
            self._last_roon_nav_id = nav_id
        def worker():
            err = ""
            try:
                self.client.play_roon_nav(nav_id, mode=mode)
            except Exception as e:
                log.warning("No se pudo iniciar reproducción en Roon (%s): %s", mode, e)
                err = str(e)

            def done():
                if err:
                    if self.parent_window is not None and hasattr(self.parent_window, "_on_playback_error"):
                        self.parent_window._on_playback_error(err)
                    else:
                        self._toast(err)
                elif label and mode in ("play_next", "queue"):
                    self._toast(label)
                return False

            GLib.idle_add(done)

        threading.Thread(target=worker, daemon=True, name="roon-play-cmd").start()

    def _play_from(self, album: QobuzAlbum, start: QobuzTrack | None = None):
        if start is not None:
            log.info("Solicitando a Roon reproducir desde pista: %s - %s", album.title, start.title)
            self._play_tracks(album.tracks, start)
        else:
            clean_id = str(album.id).removeprefix("playlist:")
            log.info("Solicitando a Roon reproducir álbum/lista: %s", album.title)
            self._dispatch_roon_play(clean_id, mode="play_now")

    def _play_tracks(self, tracks: list[QobuzTrack], start: QobuzTrack | None = None):
        """Reproduce `start` y, detrás, el resto de `tracks` hasta el final (el disco o la lista)."""
        target = start or (tracks[0] if tracks else None)
        if target is None:
            return
        ids = [str(t.id) for t in tracks]
        try:
            following = ids[ids.index(str(target.id)):]
        except ValueError:
            following = [str(target.id)]
        self._dispatch_roon_play_from(following)

    def _dispatch_roon_play_from(self, nav_ids: list[str]):
        """Como `_dispatch_roon_play`, pero la primera pista suena ya y las demás quedan detrás en orden."""
        if not nav_ids:
            return
        self._last_roon_nav_id = nav_ids[0]

        def worker():
            err = ""
            try:
                self.client.play_roon_from_here(nav_ids)
            except Exception as e:
                log.warning("No se pudo iniciar reproducción en Roon desde la pista: %s", e)
                err = str(e)

            def done():
                if err:
                    if self.parent_window is not None and hasattr(self.parent_window, "_on_playback_error"):
                        self.parent_window._on_playback_error(err)
                    else:
                        self._toast(err)
                return False

            GLib.idle_add(done)

        threading.Thread(target=worker, daemon=True, name="roon-play-from").start()

    def _play_entire_album(self, album: QobuzAlbum):
        clean_id = str(album.id).removeprefix("playlist:")
        self._dispatch_roon_play(clean_id, mode="play_now")

    def _queue_track(self, track: QobuzTrack):
        self._dispatch_roon_play(
            str(track.id),
            mode="queue",
            label=i18n.t("roon.toast.queued", title=track.title),
        )

    def _track_menu(self, track: QobuzTrack, context: list[QobuzTrack]) -> list:
        return [
            (
                "media-playback-start-symbolic",
                i18n.t("context.play_now"),
                lambda: self._play_tracks(context, track),
            ),
            (
                "media-skip-forward-symbolic",
                i18n.t("context.play_next"),
                lambda: self._dispatch_roon_play(
                    str(track.id),
                    mode="play_next",
                    label=i18n.t("roon.toast.play_next", title=track.title),
                ),
            ),
            (
                "list-add-symbolic",
                i18n.t("context.add_queue"),
                lambda: self._queue_track(track),
            ),
        ]

    def _album_menu(self, album: QobuzAlbum) -> list:
        clean_id = str(album.id).removeprefix("playlist:")
        return [
            (
                "media-playback-start-symbolic",
                self._t("qobuz.play_playlist" if album.kind == "playlist" else "qobuz.play_album"),
                lambda: self._play_entire_album(album),
            ),
            (
                "list-add-symbolic",
                i18n.t("context.add_queue"),
                lambda: self._dispatch_roon_play(
                    clean_id,
                    mode="queue",
                    label=i18n.t("roon.toast.queued", title=album.title),
                ),
            ),
        ]

    def _artist_menu(self, _artist: QobuzArtist) -> list:
        return []


class RoonConnectDialog(Adw.PreferencesWindow):
    """
    Diálogo guiado de conexión con Roon Server y receptor Roon Bridge (SlimProto):
    - Autodescubrimiento SOOD en la red local (1 clic)
    - Estado en tiempo real de autorización de la extensión y de la zona de audio «MyFlac»
    - Conexión manual por IP/puerto opcional
    """

    def __init__(self, parent=None, on_auth_changed: Callable[[], None] | None = None):
        super().__init__()
        self.client = get_roon_client()
        self.on_auth_changed = on_auth_changed
        self._closed = False
        self.set_title(i18n.t("roon.dialog.title"))
        self.set_default_size(560, 560)
        self.set_modal(True)
        if parent:
            self.set_transient_for(parent)

        self.connect("close-request", self._on_close)

        page = Adw.PreferencesPage()
        self.add(page)

        help_group = Adw.PreferencesGroup()
        help_row = Adw.ActionRow(
            title=i18n.t("service.setup_guide_row_title", service="Roon"),
            subtitle=i18n.t("service.setup_guide_row_sub"),
        )
        help_row.set_icon_name("help-browser-symbolic")
        help_row.set_activatable(True)
        help_row.add_suffix(Gtk.Image.new_from_icon_name("adw-external-link-symbolic"))
        help_row.connect("activated", lambda *_: i18n.open_service_guide("roon", self))
        help_group.add(help_row)
        page.add(help_group)

        # 1. Estado en vivo del enlace con Roon Core y del puente de audio
        self.status_group = Adw.PreferencesGroup()
        self.status_group.set_title(i18n.t("roon.dialog.status_group"))
        self.status_group.set_description(i18n.t("roon.dialog.steps_help"))
        page.add(self.status_group)

        self.core_status_row = Adw.ActionRow()
        self.core_status_row.set_icon_name("network-server-symbolic")
        self.auth_spinner = Gtk.Spinner()
        self.auth_spinner.set_visible(False)
        self.core_status_row.add_suffix(self.auth_spinner)
        self.status_group.add(self.core_status_row)

        self.bridge_status_row = Adw.ActionRow()
        self.bridge_status_row.set_icon_name("audio-card-symbolic")
        self.status_group.add(self.bridge_status_row)

        # Selector opcional de zona de Roon si hay varias zonas activas
        self.zone_model = Gtk.StringList.new([])
        self.zone_ids: list[str] = []
        self.zone_combo = Adw.ComboRow(title=i18n.t("roon.dialog.zone_row"), model=self.zone_model)
        self.zone_combo.set_subtitle(i18n.t("roon.dialog.zone_subtitle"))
        self._syncing_zones = False
        self.zone_combo.connect("notify::selected", self._on_zone_selected)
        self.status_group.add(self.zone_combo)

        # 2. Servidores Roon detectados automáticamente en la red local
        self.disc_group = Adw.PreferencesGroup()
        self.disc_group.set_title(i18n.t("roon.dialog.discovered_group"))
        btn_rescan = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        btn_rescan.add_css_class("flat")
        btn_rescan.set_valign(Gtk.Align.CENTER)
        btn_rescan.set_tooltip_text(i18n.t("roon.dialog.rescan"))
        btn_rescan.connect("clicked", lambda *_: self._start_discovery())
        self.disc_group.set_header_suffix(btn_rescan)
        page.add(self.disc_group)

        self._disc_rows: list[Gtk.Widget] = []

        # 3. Conexión manual por IP / Puerto
        manual_group = Adw.PreferencesGroup()
        manual_group.set_title(i18n.t("roon.dialog.manual_group"))
        page.add(manual_group)

        self.host_row = Adw.EntryRow(title=i18n.t("roon.dialog.host"))
        self.host_row.set_text(self.client.host)
        manual_group.add(self.host_row)

        self.port_row = Adw.EntryRow(title=i18n.t("roon.dialog.port"))
        self.port_row.set_text(str(self.client.port or 9330))
        manual_group.add(self.port_row)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btn_box.set_halign(Gtk.Align.CENTER)
        btn_box.set_margin_top(10)

        self.btn_connect = Gtk.Button(label=i18n.t("roon.dialog.connect_btn"))
        self.btn_connect.add_css_class("suggested-action")
        self.btn_connect.add_css_class("pill")
        self.btn_connect.connect("clicked", self._on_manual_connect)
        btn_box.append(self.btn_connect)

        self.btn_disconnect = Gtk.Button(label=i18n.t("roon.dialog.disconnect_btn"))
        self.btn_disconnect.add_css_class("destructive-action")
        self.btn_disconnect.add_css_class("pill")
        self.btn_disconnect.connect("clicked", self._on_disconnect)
        btn_box.append(self.btn_disconnect)

        manual_group.add(btn_box)

        self.feedback_lbl = Gtk.Label(label="")
        self.feedback_lbl.set_wrap(True)
        self.feedback_lbl.add_css_class("dim-label")
        self.feedback_lbl.set_margin_top(6)
        manual_group.add(self.feedback_lbl)

        self.client.add_status_listener(self._refresh_status_ui)
        self._refresh_status_ui()
        self._start_discovery()

    def _on_close(self, *_args):
        self._closed = True
        if self.client._status_listeners and self._refresh_status_ui in self.client._status_listeners:
            self.client._status_listeners.remove(self._refresh_status_ui)
        return False

    def _clear_disc_rows(self):
        for r in self._disc_rows:
            self.disc_group.remove(r)
        self._disc_rows.clear()

    def _start_discovery(self):
        self._clear_disc_rows()
        scanning_row = Adw.ActionRow(title=i18n.t("roon.dialog.scanning"))
        sp = Gtk.Spinner()
        sp.start()
        scanning_row.add_prefix(sp)
        self.disc_group.add(scanning_row)
        self._disc_rows.append(scanning_row)

        def worker():
            servers = discover_roon_servers(timeout=1.8)
            GLib.idle_add(lambda: (not self._closed and self._on_discovered(servers), False)[-1])

        threading.Thread(target=worker, daemon=True, name="roon-sood-scan").start()

    def _on_discovered(self, servers: list[RoonServerInfo]):
        self._clear_disc_rows()
        if not servers:
            empty = Adw.ActionRow(
                title=i18n.t("roon.dialog.none_found"),
                subtitle=i18n.t("roon.dialog.none_found_sub"),
            )
            self.disc_group.add(empty)
            self._disc_rows.append(empty)
            return

        for srv in servers:
            row = Adw.ActionRow(
                title=srv.name,
                subtitle=f"{srv.host}:{srv.port}" + (f" · Roon {srv.version}" if srv.version else ""),
            )
            row.set_icon_name("network-workgroup-symbolic")
            is_current = self.client.is_logged_in and self.client.host == srv.host and self.client.port == srv.port
            btn = Gtk.Button(
                label=i18n.t("roon.dialog.connected_tag") if is_current else i18n.t("roon.dialog.use_server_btn")
            )
            btn.set_valign(Gtk.Align.CENTER)
            btn.add_css_class("pill")
            if not is_current:
                btn.add_css_class("suggested-action")
            else:
                btn.set_sensitive(False)
            btn.connect("clicked", lambda _b, s=srv: self._connect_to(s.host, s.port))
            row.add_suffix(btn)
            self.disc_group.add(row)
            self._disc_rows.append(row)

            if not self.host_row.get_text().strip():
                self.host_row.set_text(srv.host)
                self.port_row.set_text(str(srv.port))

    def _connect_to(self, host: str, port: int):
        self.host_row.set_text(host)
        self.port_row.set_text(str(port))
        self.btn_connect.set_sensitive(False)
        self.feedback_lbl.set_text(i18n.t("roon.dialog.connecting", host=host))

        def worker():
            err = ""
            try:
                self.client.connect_to_server(host, port)
            except Exception as e:
                err = str(e)

            def done():
                if self._closed:
                    return False
                self.btn_connect.set_sensitive(True)
                self.feedback_lbl.set_text(err)
                self._refresh_status_ui()
                if self.on_auth_changed:
                    self.on_auth_changed()
                return False

            GLib.idle_add(done)

        threading.Thread(target=worker, daemon=True, name="roon-connect").start()

    def _on_manual_connect(self, _btn):
        host = self.host_row.get_text().strip()
        try:
            port = int(self.port_row.get_text().strip() or "9330")
        except ValueError:
            port = 9330
        self._connect_to(host, port)

    def _on_disconnect(self, _btn):
        self.client.logout()
        self._refresh_status_ui()
        if self.on_auth_changed:
            self.on_auth_changed()

    def _on_zone_selected(self, *_args):
        if self._syncing_zones:
            return
        idx = self.zone_combo.get_selected()
        if 0 <= idx < len(self.zone_ids):
            self.client.preferred_zone_id = self.zone_ids[idx]
            self.client._save_config()
            if self.on_auth_changed:
                self.on_auth_changed()

    def _refresh_status_ui(self):
        if self._closed:
            return
        if self.client.is_logged_in:
            self.auth_spinner.stop()
            self.auth_spinner.set_visible(False)
            self.core_status_row.set_title(
                i18n.t("roon.dialog.core_connected", name=self.client.core_name or self.client.host)
            )
            self.core_status_row.set_subtitle(f"{self.client.host}:{self.client.port}")
            self.btn_disconnect.set_visible(True)
            if self.on_auth_changed:
                self.on_auth_changed()
        elif self.client.is_waiting_authorization:
            self.auth_spinner.set_visible(True)
            self.auth_spinner.start()
            self.core_status_row.set_title(i18n.t("roon.dialog.waiting_auth_title"))
            self.core_status_row.set_subtitle(i18n.t("roon.dialog.waiting_auth_sub"))
            self.btn_disconnect.set_visible(True)
        else:
            self.auth_spinner.stop()
            self.auth_spinner.set_visible(False)
            self.core_status_row.set_title(i18n.t("roon.dialog.core_disconnected"))
            self.core_status_row.set_subtitle(i18n.t("roon.dialog.core_disconnected_sub"))
            self.btn_disconnect.set_visible(False)

        my_zone = self.client.get_myflac_zone()
        if self.client.is_bridge_connected and my_zone:
            self.bridge_status_row.set_title(
                i18n.t("roon.dialog.bridge_ready", zone=my_zone.get("display_name") or self.client.player_name)
            )
            self.bridge_status_row.set_subtitle(i18n.t("roon.dialog.bridge_ready_sub"))
        elif self.client.is_bridge_connected:
            self.bridge_status_row.set_title(
                i18n.t("roon.dialog.bridge_waiting_zone", name=self.client.player_name or "MyFlac")
            )
            self.bridge_status_row.set_subtitle(i18n.t("roon.dialog.bridge_waiting_zone_sub"))
        else:
            self.bridge_status_row.set_title(i18n.t("roon.dialog.bridge_offline"))
            self.bridge_status_row.set_subtitle(i18n.t("roon.dialog.bridge_offline_sub"))

        # Actualizar lista de zonas disponibles en Roon
        self._syncing_zones = True
        try:
            with self.client._lock:
                zones_list = list(self.client.zones.values())
            if zones_list and self.client.is_logged_in:
                self.zone_combo.set_visible(True)
                labels = [i18n.t("roon.dialog.zone_auto", name=self.client.player_name or "MyFlac")]
                ids = [""]
                selected_idx = 0
                for i, z in enumerate(zones_list, start=1):
                    zid = z.get("zone_id", "")
                    zname = z.get("display_name") or zid
                    labels.append(zname)
                    ids.append(zid)
                    if self.client.preferred_zone_id and zid == self.client.preferred_zone_id:
                        selected_idx = i
                self.zone_ids = ids
                self.zone_model.splice(0, self.zone_model.get_n_items(), labels)
                self.zone_combo.set_selected(selected_idx)
            else:
                self.zone_combo.set_visible(False)
        finally:
            self._syncing_zones = False
