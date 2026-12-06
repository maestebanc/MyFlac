"""Ventana principal de MyFlac (GTK4 / Libadwaita)."""
from __future__ import annotations

import os
import threading
import time

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk

from ..audio import upnp
from ..audio.devices import AudioDevice, base_node_name, find_device_by_id, get_default_device
from ..audio.engine import AudioEngine, PlaybackState
from ..audio.track import AudioTrack, load_track
from ..audio.mpris import MprisServer
from ..config import ROON_AVAILABLE, SPOTIFY_AVAILABLE, TIDAL_AVAILABLE, is_device_exclusive_enabled, save_config, set_device_exclusive_enabled
from ..hires_cover import HiResCoverService
from ..music_info import MusicInfoService
from .. import __version__
from ..constants import APP_ID, APP_NAME
from ..library.db import LibraryDB
from ..library.scanner import LibraryScanner
from ..logger import get_logger
from .. import i18n
from .backdrop import DEFAULT_INTENSITY, ArtistBackdrop
from .column_browser import ColumnBrowserView
from .cover_popup import CoverPopup
from .shortcuts import build_shortcuts_dialog, handle_playback_key
from .device_popover import DeviceSelectionDialog
from .inspector_panel import InspectorPanel
from .library_setup_dialog import LibrarySetupDialog
from .mini_player import MiniPlayerWindow
from .player_bar import PlayerBar
from .qobuz_view import QobuzView
from .tidal_view import TidalView
from .style import apply_theme

if SPOTIFY_AVAILABLE:
    from .spotify_view import SpotifyView

if ROON_AVAILABLE:
    from ..streaming.roon_client import get_roon_client
    from .roon_view import RoonView

# Altura por defecto (px) de los paneles Artista/Álbum sobre la lista de temas
DEFAULT_BROWSER_SPLIT = 430
# Segundos que debe sonar una pista antes de precargar sus fichas
INFO_PREFETCH_DELAY = 8

log = get_logger("ui.main_window")


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application, cfg: dict):
        super().__init__(application=app)
        self.set_title(f"{APP_NAME} {__version__}")
        self.set_icon_name(APP_ID)
        w = max(1200, cfg.get("window_width", 1280))
        h = max(800, cfg.get("window_height", 850))
        self.set_default_size(w, h)
        if cfg.get("window_maximized", False):
            self.maximize()

        self.cfg = cfg
        self._inhibit_cookie: int = 0
        self.play_queue: list[AudioTrack] = []
        self._pending_activation: AudioTrack | None = None
        self._restored_stream_track: AudioTrack | None = None
        self._restored_roon_nav_id: str = ""
        self.mini_player: MiniPlayerWindow | None = None
        self._initial_startup_done = False

        # 1. Base de datos y escáner de biblioteca musical
        self.db = LibraryDB()
        self.scanner = LibraryScanner(self.db)

        # 2. Inicializar motor de audio a través del mezclador del sistema
        dev_id = cfg.get("audio_device_id", "default")
        # Las salidas de red hay que descubrirlas antes de usarlas: se restauran en segundo plano
        saved_remote_id = dev_id if dev_id.startswith(upnp.REMOTE_PREFIX) else ""
        if saved_remote_id:
            dev_id = "default"
        ex_mode = False
        if dev_id != "default":
            ex_mode = is_device_exclusive_enabled(cfg, dev_id)
        self.engine = AudioEngine(
            device_id=dev_id,
            volume=cfg.get("software_volume", 1.0),
            exclusive=ex_mode,
        )
        self.engine.set_levels_enabled(cfg.get("oscilloscope_enabled", True))
        upnp.start_background_discovery()
        self._saved_remote_id = saved_remote_id

        # 3. Servidor D-Bus MPRIS2 (control por teclas multimedia, auriculares y GNOME)
        self.mpris = MprisServer(window=self, engine=self.engine)

        # 3.1 Vistas de Spotify y Roon
        self.spotify_view: SpotifyView | None = None
        self.roon_view: RoonView | None = None
        self.roon_client = get_roon_client() if ROON_AVAILABLE else None

        # 4. Configurar vistas de UI
        self._build_ui()
        self._setup_actions_and_shortcuts()

        # 4. Cablear eventos de reproducción automática de listas y puente Roon Bridge
        self.engine.on_track_finished = self._on_track_finished
        self.engine.on_error = self._on_playback_error
        self.engine.add_state_listener(self._on_engine_state_changed)
        self.engine.add_track_listener(self._on_engine_track_changed)
        self.engine.add_output_listener(self._update_output_status)
        if self.roon_client is not None:
            self.roon_client.engine_stream_position_cb = self.engine.get_raw_stream_position
            self.roon_client.on_bridge_track = self._on_roon_bridge_track
            self.roon_client.on_bridge_metadata = self._on_roon_bridge_metadata
            self.roon_client.on_bridge_pause = self._on_roon_bridge_pause
            self.roon_client.on_bridge_resume = self._on_roon_bridge_resume
            self.roon_client.on_bridge_stop = self._on_roon_bridge_stop
            if not bool(self.cfg.get("roon_enabled", True)):
                self.roon_client.bridge.stop()
        if self._saved_remote_id:
            self._restore_remote_output(self._saved_remote_id)

        # Ajuste inteligente del panel inspector al redimensionar / maximizar
        self.connect("map", lambda *_: GLib.idle_add(self._on_window_mapped))
        self.connect("notify::maximized", lambda *_: GLib.idle_add(self._adjust_paned_position))

        # Registrar listener para cambios dinámicos de idioma y tema
        i18n.add_language_listener(self._on_language_changed)
        style_mgr = Adw.StyleManager.get_default()
        if style_mgr:
            style_mgr.connect("notify::dark", lambda *_: self._update_theme_button_ui())

        # Guardar dimensiones al cerrar
        self.connect("close-request", self._on_close_request)

        # Notificar estado inicial al inspector
        self._update_output_status()

        # Restaurar inmediatamente el estado de la sesión guardada (servicio, álbum, pista, posición)
        self._restore_saved_session_state()

    def _build_ui(self):
        self.toolbar_view = Adw.ToolbarView()

        # HeaderBar
        self.header_bar = Adw.HeaderBar()
        self.toolbar_view.add_top_bar(self.header_bar)

        # Indicador / Botón de escaneo a la izquierda
        scan_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        scan_box.set_valign(Gtk.Align.CENTER)

        self.btn_scan = Gtk.Button()
        self.btn_scan.set_icon_name("view-refresh-symbolic")
        self.btn_scan.set_tooltip_text(i18n.t("header.scan_library"))
        self.btn_scan.connect("clicked", lambda *_: self._trigger_library_scan(quick=True, silent=False))
        scan_box.append(self.btn_scan)

        self.spinner = Gtk.Spinner()
        self.spinner.set_visible(False)
        scan_box.append(self.spinner)

        self.scan_status_label = Gtk.Label(label="")
        self.scan_status_label.add_css_class("dim-label")
        self.scan_status_label.set_visible(False)
        scan_box.append(self.scan_status_label)

        self.header_bar.pack_start(scan_box)

        # Conmutador de vista superior: [ Biblioteca | Qobuz ]
        self.view_switcher_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.view_switcher_box.add_css_class("linked")
        self.view_switcher_box.set_valign(Gtk.Align.CENTER)
        self.view_switcher_box.set_margin_start(10)

        self.btn_view_library = Gtk.ToggleButton(label=i18n.t("nav.library"))
        self.btn_view_library.set_active(True)
        self.btn_view_library.set_tooltip_text(i18n.t("nav.library_tooltip"))
        self.btn_view_library.connect("toggled", self._on_view_mode_toggled)

        self.btn_view_qobuz = Gtk.ToggleButton(label=i18n.t("nav.qobuz"))
        self.btn_view_qobuz.set_group(self.btn_view_library)
        self.btn_view_qobuz.set_tooltip_text(i18n.t("nav.qobuz_tooltip"))
        self.btn_view_qobuz.connect("toggled", self._on_view_mode_toggled)

        self.btn_view_tidal = Gtk.ToggleButton(label=i18n.t("nav.tidal"))
        self.btn_view_tidal.set_group(self.btn_view_library)
        self.btn_view_tidal.set_tooltip_text(i18n.t("nav.tidal_tooltip"))
        self.btn_view_tidal.connect("toggled", self._on_view_mode_toggled)

        self.btn_view_spotify = None
        if SPOTIFY_AVAILABLE:
            self.btn_view_spotify = Gtk.ToggleButton(label=i18n.t("nav.spotify"))
            self.btn_view_spotify.set_group(self.btn_view_library)
            self.btn_view_spotify.set_tooltip_text(i18n.t("nav.spotify_tooltip"))
            self.btn_view_spotify.connect("toggled", self._on_view_mode_toggled)

        self.btn_view_roon = None
        if ROON_AVAILABLE:
            self.btn_view_roon = Gtk.ToggleButton(label=i18n.t("nav.roon"))
            self.btn_view_roon.set_group(self.btn_view_library)
            self.btn_view_roon.set_tooltip_text(i18n.t("nav.roon_tooltip"))
            self.btn_view_roon.connect("toggled", self._on_view_mode_toggled)

        self.view_switcher_box.append(self.btn_view_library)
        self.view_switcher_box.append(self.btn_view_qobuz)
        self.view_switcher_box.append(self.btn_view_tidal)
        if self.btn_view_spotify:
            self.view_switcher_box.append(self.btn_view_spotify)
        if self.btn_view_roon:
            self.view_switcher_box.append(self.btn_view_roon)
        self.header_bar.pack_start(self.view_switcher_box)

        # Título limpio en el centro con versión
        self.window_title = Adw.WindowTitle(title=f"{APP_NAME} {__version__}")
        self.header_bar.set_title_widget(self.window_title)

        # Botón de búsqueda desplegable
        self.btn_search = Gtk.ToggleButton()
        self.btn_search.set_icon_name("system-search-symbolic")
        self.btn_search.set_tooltip_text(i18n.t("header.search_tooltip"))

        # Botón para cambiar entre modo claro y oscuro (junto a la lupa)
        self.btn_theme = Gtk.Button()
        self.btn_theme.connect("clicked", lambda *_: self._toggle_theme())
        self._update_theme_button_ui()

        # Botón para activar Mini-Reproductor
        self.btn_mini_player = Gtk.Button()
        _display = Gdk.Display.get_default()
        _theme = Gtk.IconTheme.get_for_display(_display) if _display else None
        _mini_icon = "window-pop-out-symbolic" if (_theme and _theme.has_icon("window-pop-out-symbolic")) else "window-restore-symbolic"
        self.btn_mini_player.set_icon_name(_mini_icon)
        self.btn_mini_player.set_tooltip_text(i18n.t("header.mini_player"))
        self.btn_mini_player.connect("clicked", lambda *_: self._open_mini_player())

        # Botón para activar Super-Reproductor a Pantalla Completa
        self.btn_fullscreen = Gtk.Button()
        self.btn_fullscreen.set_icon_name("view-fullscreen-symbolic")
        self.btn_fullscreen.set_tooltip_text(i18n.t("header.super_player"))
        self.btn_fullscreen.connect("clicked", lambda *_: self._open_super_player())

        # Menú principal a la derecha
        self.menu_btn = Gtk.MenuButton()
        self.menu_btn.set_icon_name("open-menu-symbolic")
        self._rebuild_menu()

        # Empaquetar en el extremo derecho (orden visual LTR: Tema, Buscar, Mini-Reproductor, Super-Reproductor, Menú)
        self.header_bar.pack_end(self.menu_btn)
        self.header_bar.pack_end(self.btn_fullscreen)
        self.header_bar.pack_end(self.btn_mini_player)
        self.header_bar.pack_end(self.btn_search)
        self.header_bar.pack_end(self.btn_theme)

        # Barra de búsqueda desplegable debajo de la cabecera (Gtk.SearchBar)
        self.search_bar = Gtk.SearchBar()
        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text(i18n.t("header.search_placeholder"))
        self.search_entry.set_size_request(340, -1)
        self.search_entry.connect(
            "search-changed",
            lambda entry: self.browser.set_search_query(entry.get_text()),
        )
        self.search_bar.set_child(self.search_entry)
        self.search_bar.connect_entry(self.search_entry)
        self.search_bar.set_key_capture_widget(self)
        self.btn_search.bind_property(
            "active",
            self.search_bar,
            "search-mode-enabled",
            GObject.BindingFlags.BIDIRECTIONAL,
        )

        self.toolbar_view.add_top_bar(self.search_bar)

        # Panel central dividido (Paned: Navegador de biblioteca | Inspector audiófilo)
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.set_resize_start_child(True)
        self.paned.set_resize_end_child(False)
        self.paned.set_shrink_start_child(False)
        self.paned.set_shrink_end_child(False)

        # Navegador multicolumnas estilo iTunes (Artista -> Álbum -> Tema)
        self.browser = ColumnBrowserView(
            db=self.db,
            on_track_activate=self._on_user_track_activated,
            on_play_next_queue=self._on_play_next_queue,
            on_add_to_queue=self._on_add_to_queue,
        )
        # La biblioteca, con la foto del artista en reproducción desenfocada de fondo
        self.library_backdrop = ArtistBackdrop(
            self.browser,
            enabled=self.cfg.get("backdrop_enabled", False),
            intensity=self.cfg.get("backdrop_intensity", DEFAULT_INTENSITY),
        )

        # Contenedor conmutable: [ Biblioteca local | Qobuz Hi-Res ]
        self.main_stack = Gtk.Stack()
        self.main_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.main_stack.set_transition_duration(180)
        self.main_stack.set_hexpand(True)
        self.main_stack.set_vexpand(True)

        # Vista 1: Biblioteca local de archivos
        self.main_stack.add_named(self.library_backdrop, "library")

        # Vista 2: Qobuz con filtros por género y categorías
        self.qobuz_view = QobuzView(
            on_track_activate=self._on_user_track_activated,
            on_queue_track=self._on_add_to_queue,
            on_play_list=self._on_play_tracks,
            on_play_next=self._on_play_next_queue,
            parent_window=self,
        )
        self.qobuz_view.on_album_selected = self._on_streaming_album_selected
        self.main_stack.add_named(self.qobuz_view, "qobuz")

        # Vista 3: TIDAL (misma vista con el cliente de la API oficial de TIDAL), si está activado
        self.tidal_view = None
        if TIDAL_AVAILABLE:
            self.tidal_view = TidalView(
                on_track_activate=self._on_user_track_activated,
                on_queue_track=self._on_add_to_queue,
                on_play_list=self._on_play_tracks,
                on_play_next=self._on_play_next_queue,
                parent_window=self,
            )
            self.tidal_view.on_album_selected = self._on_streaming_album_selected
            self.main_stack.add_named(self.tidal_view, "tidal")

        # Vista 4: Spotify, si está activado
        if SPOTIFY_AVAILABLE:
            self.spotify_view = SpotifyView(
                on_track_activate=self._on_user_track_activated,
                on_queue_track=self._on_add_to_queue,
                on_play_list=self._on_play_tracks,
                on_play_next=self._on_play_next_queue,
                parent_window=self,
            )
            self.spotify_view.on_album_selected = self._on_streaming_album_selected
            self.main_stack.add_named(self.spotify_view, "spotify")

        # Vista 5: Roon Server & Roon Bridge Bit-Perfect, si está activado
        if ROON_AVAILABLE:
            self.roon_view = RoonView(
                on_track_activate=self._on_user_track_activated,
                on_queue_track=self._on_add_to_queue,
                on_play_list=self._on_play_tracks,
                on_play_next=self._on_play_next_queue,
                parent_window=self,
            )
            self.roon_view.on_album_selected = self._on_streaming_album_selected
            self.main_stack.add_named(self.roon_view, "roon")

        self.paned.set_start_child(self.main_stack)
        self.apply_streaming_services()

        # Panel Inspector de audio con visualizadores en tiempo real
        self.inspector = InspectorPanel(engine=self.engine)
        self.inspector.on_album_activate = self._on_album_activate_from_inspector
        self.inspector.on_artist_clicked = self._on_player_bar_artist_clicked
        self.inspector.on_album_clicked = self._on_player_bar_album_clicked
        self.inspector.on_visualizer_mode_changed = self._on_visualizer_mode_changed
        self.paned.set_end_child(self.inspector)

        # Barra inferior del reproductor (altura acotada a 64px)
        self.player_bar = PlayerBar(
            engine=self.engine,
            on_device_click=lambda: None,
        )
        self.player_bar.on_play_pause_clicked = self._toggle_play_pause
        self.player_bar.on_previous_clicked = self._play_previous
        self.player_bar.on_next_clicked = self._play_next
        self.player_bar.on_repeat_clicked = self._cycle_repeat_mode
        self.player_bar.on_shuffle_toggled = self._on_shuffle_toggled
        self.player_bar.on_clear_queue_clicked = self._on_clear_queue
        self.player_bar.on_queue_track_removed = self._on_remove_from_queue
        self.player_bar.on_device_selected = self._on_device_selected
        self.player_bar.on_device_exclusive_toggled = self._on_device_exclusive_toggled
        self.player_bar.is_device_exclusive_enabled_cb = lambda dev: (
            not self._is_spotify_context() and is_device_exclusive_enabled(self.cfg, dev)
        )
        self.player_bar.is_exclusive_allowed_cb = lambda: not self._is_spotify_context()
        self.player_bar.is_network_allowed_cb = lambda: not self._is_spotify_context()
        self.player_bar.on_exclusive_toggled = self._on_exclusive_toggled
        self.player_bar.on_cover_clicked = self._toggle_cover_popup
        self.player_bar.on_artist_clicked = self._on_player_bar_artist_clicked
        self.player_bar.on_album_clicked = self._on_player_bar_album_clicked
        self._sync_exclusive_for_context()

        # Inicializar estado visual de repeat y shuffle desde configuración
        self._apply_repeat_ui(self.cfg.get("repeat_mode", "none"))
        self._apply_shuffle_ui(bool(self.cfg.get("shuffle", False)))

        # Vincular el osciloscopio de la mini-portada al panel inspector
        self.inspector._player_bar = self.player_bar
        is_scope = (self.inspector.visualizer_mode == 0) and getattr(self.inspector, "_oscilloscope_enabled", True)
        self.player_bar.set_bar_oscilloscope_enabled(is_scope)

        # Contenedor inferior: Barra de progreso azul no obstructiva + Barra del reproductor
        self.bottom_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        # Barra de progreso: delgada línea azul de 2px justo encima del minireproductor
        self.scan_progress_bar = Gtk.ProgressBar()
        self.scan_progress_bar.add_css_class("scan-progress-line")
        self.scan_progress_bar.set_visible(False)
        self.scan_progress_bar.set_fraction(0.0)

        self.bottom_box.append(self.scan_progress_bar)
        self.bottom_box.append(self.player_bar)

        self.toolbar_view.set_content(self.paned)
        self.toolbar_view.add_bottom_bar(self.bottom_box)
        self.toast_overlay = Adw.ToastOverlay()
        self.toast_overlay.set_child(self.toolbar_view)

        # Portada a gran tamaño superpuesta a toda la ventana (clic en la mini carátula de la barra)
        self.cover_popup = CoverPopup()
        root_overlay = Gtk.Overlay()
        root_overlay.set_child(self.toast_overlay)
        root_overlay.add_overlay(self.cover_popup)
        self.set_content(root_overlay)
        self._setup_browser_split()

    # -------------------------------------------------------------------------
    # Altura de los paneles Artista/Álbum: fija por defecto; si el usuario mueve el divisor,
    # su posición se guarda como preferencia
    # -------------------------------------------------------------------------
    def _setup_browser_split(self):
        self._split_moved_by_user = False
        v_paned = self.browser.v_paned
        v_paned.set_position(int(self.cfg.get("browser_split_position", DEFAULT_BROWSER_SPLIT)))
        drag = Gtk.GestureDrag()
        drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        drag.connect("drag-begin", self._on_split_drag_begin)
        v_paned.add_controller(drag)

    def _on_split_drag_begin(self, _gesture, _x, y):
        # Solo cuenta si el arrastre empieza sobre el divisor (no en las listas)
        if abs(y - self.browser.v_paned.get_position()) <= 8:
            self._split_moved_by_user = True

    def _on_window_mapped(self):
        self._adjust_paned_position()
        if not self._initial_startup_done:
            self._initial_startup_done = True
            if getattr(self, "_needs_initial_setup", False):
                self._show_library_setup_dialog()
            elif self.cfg.get("library_folders"):
                # Escaneo RÁPIDO y transparente en segundo plano (no bloquea el inicio ni la UI)
                log.info("Iniciando escaneo rápido de inicio en segundo plano...")
                GLib.idle_add(lambda: self._trigger_library_scan(quick=True, silent=True))

    @staticmethod
    def _serialize_album(album) -> dict:
        if album is None:
            return {}
        return {
            "album_id": str(album.id or ""),
            "title": album.title or "",
            "artist": album.artist or "",
            "artist_id": str(album.artist_id or ""),
            "cover_url": album.cover_url or "",
            "release_date": album.release_date or "",
            "hires": bool(album.hires),
            "maximum_bit_depth": int(album.maximum_bit_depth or 16),
            "maximum_sampling_rate": float(album.maximum_sampling_rate or 44.1),
            "genre_name": album.genre_name or "",
            "kind": album.kind or "album",
            "tracks_count": int(album.tracks_count or 0),
            "custom_badge": getattr(album, "_custom_badge", "") or "",
        }

    def _streaming_views_map(self) -> dict[str, QobuzView | None]:
        return {
            "qobuz": getattr(self, "qobuz_view", None),
            "tidal": getattr(self, "tidal_view", None),
            "spotify": getattr(self, "spotify_view", None),
            "roon": getattr(self, "roon_view", None),
        }

    def _on_streaming_album_selected(self, service: str, album):
        sess = dict(self.cfg.get("last_session") or {})
        views = dict(sess.get("views") or {})
        views[service] = self._serialize_album(album)
        sess["views"] = views
        self.cfg["last_session"] = sess
        save_config(self.cfg)

    def _save_session_state(self):
        """Persiste la vista activa, el disco abierto en cada servicio y la pista actual (local o streaming)."""
        sess = dict(self.cfg.get("last_session") or {})
        views = dict(sess.get("views") or {})
        for svc, view in self._streaming_views_map().items():
            if view is not None and view.selected_album is not None:
                views[svc] = self._serialize_album(view.selected_album)
        sess["views"] = views

        if hasattr(self, "browser") and self.browser:
            self.cfg["last_artist"] = self.browser.current_artist
            self.cfg["last_album"] = self.browser.current_album

        active_track = self.engine.current_track or self._restored_stream_track
        if active_track is not None:
            is_stream = bool(getattr(active_track, "is_stream", False))
            svc = active_track.stream_service if is_stream else "library"
            pos = (
                float(self.engine.position or 0.0)
                if self.engine.current_track is active_track
                else float(getattr(active_track, "_saved_position", 0.0) or 0.0)
            )
            if not is_stream:
                self.cfg["last_track_path"] = active_track.filepath
                self.cfg["last_position"] = pos
            sid = getattr(active_track, "stream_id", "") or ""
            raw_tid = sid.split(":", 1)[1] if ":" in sid else sid
            alb_id = str(getattr(active_track, "_source_album_id", "") or "")
            if is_stream and not alb_id:
                v = self._streaming_views_map().get(svc)
                if v is not None and v.selected_album is not None:
                    alb_id = str(v.selected_album.id or "")
            roon_nav = ""
            if svc == "roon":
                roon_nav = (
                    (self.roon_view._last_roon_nav_id if self.roon_view else "")
                    or self._restored_roon_nav_id
                )
            sess["track"] = {
                "is_stream": is_stream,
                "service": svc,
                "filepath": "" if is_stream else active_track.filepath,
                "stream_id": sid,
                "raw_track_id": raw_tid,
                "album_id": alb_id,
                "artist_id": str(getattr(active_track, "_source_artist_id", "") or ""),
                "roon_nav_id": roon_nav,
                "title": active_track.title or "",
                "artist": active_track.artist or "",
                "album": active_track.album or "",
                "track_number": active_track.track_number,
                "duration": float(active_track.duration or 0.0),
                "sample_rate": int(active_track.sample_rate or 44100),
                "bits_per_sample": int(active_track.bits_per_sample or 16),
                "channels": int(active_track.channels or 2),
                "bitrate": int(active_track.bitrate or 0),
                "format_name": active_track.format_name or "FLAC",
                "cover_url": active_track.cover_url or "",
                "position": pos,
            }

        visible_view = self.main_stack.get_visible_child_name() if hasattr(self, "main_stack") else ""
        if self.engine.state == PlaybackState.PLAYING and active_track is not None:
            self.cfg["last_view"] = active_track.stream_service if getattr(active_track, "is_stream", False) else "library"
        elif visible_view:
            self.cfg["last_view"] = visible_view
        self.cfg["last_session"] = sess

    def _build_restored_stream_track(self, td: dict) -> AudioTrack | None:
        svc = td.get("service") or ""
        if not svc or svc == "library":
            return None
        raw_id = str(td.get("raw_track_id") or "")
        sid = td.get("stream_id") or (f"{svc}:{raw_id}" if raw_id else f"{svc}:restored")
        ext = "ogg" if svc == "spotify" else "flac"
        track = AudioTrack(
            filepath="",
            filename=f"{svc}_{raw_id or 'restored'}.{ext}",
            title=td.get("title") or "",
            artist=td.get("artist") or "",
            album=td.get("album") or "",
            album_artist=td.get("artist") or "",
            track_number=td.get("track_number"),
            duration=float(td.get("duration") or 0.0),
            sample_rate=int(td.get("sample_rate") or 44100),
            bits_per_sample=int(td.get("bits_per_sample") or 16),
            channels=int(td.get("channels") or 2),
            bitrate=int(td.get("bitrate") or 0),
            format_name=td.get("format_name") or ("Spotify" if svc == "spotify" else "FLAC"),
            cover_url=td.get("cover_url") or "",
            is_stream=True,
            stream_id=sid,
        )
        track._source_album_id = str(td.get("album_id") or "")
        track._source_artist_id = str(td.get("artist_id") or "")
        track._saved_position = float(td.get("position") or 0.0)

        view = self._streaming_views_map().get(svc)
        if view is not None and raw_id and svc in ("qobuz", "spotify", "tidal"):
            from ..streaming.qobuz_client import QobuzTrack

            qt_id: int | str = int(raw_id) if (svc == "qobuz" and raw_id.isdigit()) else raw_id
            qt = QobuzTrack(
                id=qt_id,  # type: ignore[arg-type]
                title=track.title,
                artist=track.artist,
                album_title=track.album,
                duration=track.duration,
                track_number=track.track_number or 1,
                hires=track.is_hires,
                bit_depth=track.bits_per_sample,
                sample_rate=track.sample_rate,
                cover_url=track.cover_url,
                streamable=True,
                album_id=track._source_album_id,
            )
            if svc == "spotify":
                track.stream_resolver = lambda q=qt, c=view.client: c.get_stream_info(q)
            else:
                track.stream_resolver = lambda tid=qt_id, c=view.client: c.get_stream_info(tid)
        return track

    def _restore_saved_session_state(self):
        """Restaura el último servicio activo, el álbum abierto y la pista en reproducción al cerrar."""
        configured_folders = self.cfg.get("library_folders", [])
        db_folders = self.db.get_library_folders()
        all_folders = list(dict.fromkeys(configured_folders + db_folders))
        valid_folders = [f for f in all_folders if os.path.isdir(f)]

        sess = self.cfg.get("last_session") or {}
        saved_views = sess.get("views") or {}
        track_dict = sess.get("track") or {}
        is_stream_track = bool(track_dict.get("is_stream"))
        track_svc = (track_dict.get("service") or "") if is_stream_track else ("library" if track_dict else "")

        # Si había una pista activa y last_view no coincide con ningún servicio desactivado, asegurar la pestaña
        if track_svc and not self.cfg.get("last_view"):
            self.cfg["last_view"] = track_svc
        self.apply_streaming_services()

        if valid_folders:
            self._needs_initial_setup = False
            self.cfg["library_folders"] = valid_folders
            save_config(self.cfg)
            for f in valid_folders:
                self.db.add_library_folder(f)
        else:
            log.info("No hay carpetas de biblioteca local configuradas.")
            if not self.cfg.get("library_setup_dismissed", False) and self.cfg.get("last_view", "library") == "library":
                self._needs_initial_setup = True

        # 1. Programar restauración de álbum abierto en cada vista de streaming
        views_map = self._streaming_views_map()
        for svc, v in views_map.items():
            if v is None:
                continue
            alb_info = dict(saved_views.get(svc) or {})
            if is_stream_track and track_svc == svc:
                if not alb_info.get("album_id") and track_dict.get("album_id"):
                    alb_info["album_id"] = track_dict["album_id"]
                if not alb_info.get("title") and track_dict.get("album"):
                    alb_info["title"] = track_dict["album"]
                    alb_info["artist"] = track_dict.get("artist") or ""
                    alb_info["cover_url"] = track_dict.get("cover_url") or ""

                def on_ready(audio_tracks: list[AudioTrack], matched, _svc=svc):
                    if self.engine.current_track is not None or self._restored_stream_track is None:
                        return
                    if getattr(self._restored_stream_track, "stream_service", "") != _svc:
                        return
                    if _svc == "roon" and matched is not None:
                        self._restored_roon_nav_id = str(matched.id)
                        return
                    if isinstance(matched, AudioTrack):
                        prev = self._restored_stream_track
                        if prev.cover_loaded and not matched.cover_loaded:
                            matched.cover_data = prev.cover_data
                            matched.cover_mime = prev.cover_mime
                            matched._cover_state = "loaded"
                        matched._saved_position = getattr(prev, "_saved_position", 0.0)
                        self._restored_stream_track = matched
                        rest = audio_tracks[1:]
                        for qt in rest:
                            qt._from_context = True
                        self.play_queue = rest
                        self.player_bar.update_queue(self.play_queue)

                if alb_info:
                    v.schedule_session_restore(alb_info, track_dict, on_tracks_ready=on_ready)
            elif alb_info:
                v.schedule_session_restore(alb_info)

        # 2. Si la última pista activa era de streaming (Qobuz, Spotify, Roon, TIDAL), restaurarla en PlayerBar e Inspector
        if is_stream_track:
            if valid_folders:
                self.browser.load_initial_data(
                    initial_artist=self.cfg.get("last_artist", "__ALL__"),
                    initial_album=self.cfg.get("last_album", "__ALL__"),
                )
            restored = self._build_restored_stream_track(track_dict)
            if restored is not None:
                self._restored_stream_track = restored
                self._restored_roon_nav_id = str(track_dict.get("roon_nav_id") or "")
                self._sync_exclusive_for_context(restored)
                self.inspector.set_track(restored)
                self.player_bar.set_track(restored)
                saved_pos = float(track_dict.get("position") or 0.0)
                if restored.duration > 0:
                    self.player_bar._on_position_updated(min(saved_pos, restored.duration), restored.duration)
                self.library_backdrop.set_artist(restored.artist)
                for v in views_map.values():
                    if v is not None:
                        v.set_playing_track(restored, False, True)

                def refresh_restored_cover():
                    if self._restored_stream_track is restored and self.engine.current_track is None:
                        self.inspector.set_track(restored)
                        self.player_bar.set_track(restored)

                restored.load_cover_async(refresh_restored_cover)
                return

        # 3. Pista de biblioteca local (o sin pista previa)
        if not valid_folders:
            return

        last_path = (track_dict.get("filepath") if track_dict and not is_stream_track else "") or self.cfg.get("last_track_path", "")
        last_artist = self.cfg.get("last_artist", "__ALL__")
        last_album = self.cfg.get("last_album", "__ALL__")
        known_selection = last_artist and last_artist != "__ALL__" and last_album and last_album != "__ALL__"

        # Carga instantánea de los datos indexados en SQLite filtrados por el estado previo
        if known_selection or not last_path:
            self.browser.load_initial_data(initial_artist=last_artist, initial_album=last_album)
        if not last_path:
            if self.main_stack.get_visible_child_name() == "library":
                self._show_first_track()
            return

        # La pista anterior (metadatos y portada) se lee en otro hilo: si está en una unidad de red,
        # el arranque no se congela esperando al servidor
        def load_last():
            track = None
            try:
                if os.path.exists(last_path):
                    track = load_track(last_path)
                    if track:
                        track.get_cover_image_bytes()
            except Exception as e:
                log.warning("No se pudo cargar la pista previa para restaurar estado: %s", e)
            GLib.idle_add(self._finish_session_restore, track, None if known_selection else (last_artist, last_album))

        threading.Thread(target=load_last, name="session-restore", daemon=True).start()

    def _finish_session_restore(self, last_track: AudioTrack | None, pending_selection) -> bool:
        if pending_selection is not None:
            # Si last_artist o last_album no estaban guardados, se deducen de la última pista
            last_artist, last_album = pending_selection
            if last_track:
                if (not last_artist or last_artist == "__ALL__") and last_track.artist:
                    last_artist = last_track.artist
                if (not last_album or last_album == "__ALL__") and last_track.album:
                    last_album = last_track.album
            self.browser.load_initial_data(initial_artist=last_artist, initial_album=last_album)

        if last_track is None or self.engine.current_track is not None or self._restored_stream_track is not None:
            # Sin pista previa, o el usuario ya eligió otra mientras se cargaba
            if self.engine.current_track is None and self._restored_stream_track is None and self.main_stack.get_visible_child_name() == "library":
                self._show_first_track()
            return False
        try:
            log.info("Restaurando pista de sesión anterior: '%s'", last_track.title)
            self.inspector.set_track(last_track)
            self.player_bar.set_track(last_track)
            sess_track = (self.cfg.get("last_session") or {}).get("track") or {}
            last_pos = float(sess_track.get("position") if not sess_track.get("is_stream") and "position" in sess_track else self.cfg.get("last_position", 0.0))
            self.engine.load_track(last_track, play_now=False, initial_position=last_pos)
            self.browser.set_current_playing_track(last_track, is_paused=True)
            self.player_bar._on_position_updated(last_pos, last_track.duration)
            self.library_backdrop.set_artist(last_track.artist)
        except Exception as e:
            log.warning("No se pudo restaurar la reproducción de sesión previa: %s", e)
        return False

    def _show_first_track(self):
        first_track = self.browser.get_selected_or_first_track()
        if first_track and not self.inspector.current_track and self._restored_stream_track is None:
            def show():
                if not self.inspector.current_track and self.engine.current_track is None and self._restored_stream_track is None:
                    self.inspector.set_track(first_track)
                    self.player_bar.set_track(first_track)
            first_track.load_cover_async(show)

    def _show_library_setup_dialog(self):
        tidal_on = TIDAL_AVAILABLE and self.tidal_view is not None and bool(self.cfg.get("tidal_enabled", False))
        qobuz_on = bool(self.cfg.get("qobuz_enabled", True))
        spotify_on = SPOTIFY_AVAILABLE and self.spotify_view is not None and bool(self.cfg.get("spotify_enabled", True))
        roon_on = ROON_AVAILABLE and self.roon_view is not None and bool(self.cfg.get("roon_enabled", True))
        dlg = LibrarySetupDialog(
            parent=self,
            on_folder_chosen=self._on_initial_folder_chosen,
            on_skip=self._on_initial_setup_dismissed,
            on_streaming_chosen=self._on_initial_setup_streaming,
            tidal_enabled=tidal_on,
            qobuz_enabled=qobuz_on,
            spotify_enabled=spotify_on,
            roon_enabled=roon_on,
        )
        dlg.present()

    def _on_initial_setup_dismissed(self):
        log.info("Configuración inicial de biblioteca omitida por el usuario.")
        self.cfg["library_setup_dismissed"] = True
        save_config(self.cfg)

    def _on_initial_setup_streaming(self, service: str):
        log.info("Configuración inicial: pasando directamente a streaming (%s).", service)
        self.cfg["library_setup_dismissed"] = True
        save_config(self.cfg)
        if service == "tidal" and hasattr(self, "btn_view_tidal") and self.btn_view_tidal.get_visible():
            self.btn_view_tidal.set_active(True)
        elif service == "qobuz" and hasattr(self, "btn_view_qobuz") and self.btn_view_qobuz.get_visible():
            self.btn_view_qobuz.set_active(True)
        elif service == "spotify" and self.btn_view_spotify and self.btn_view_spotify.get_visible():
            self.btn_view_spotify.set_active(True)
        elif service == "roon" and self.btn_view_roon and self.btn_view_roon.get_visible():
            self.btn_view_roon.set_active(True)

    def _on_initial_folder_chosen(self, folder_path: str):
        log.info("Carpeta inicial seleccionada: %s", folder_path)
        self.cfg["library_setup_dismissed"] = True
        folders = self.cfg.setdefault("library_folders", [])
        if folder_path not in folders:
            folders.append(folder_path)
            save_config(self.cfg)
        self.db.add_library_folder(folder_path)

        # Iniciar escaneo completo de la nueva carpeta
        self._trigger_library_scan(quick=False, silent=False)

    def _trigger_library_scan(self, quick: bool = True, silent: bool = False):
        folders = self.cfg.get("library_folders", [])
        if not folders:
            self._show_library_setup_dialog()
            return
        if self.scanner.is_scanning:
            return

        bar_tid = getattr(self, "_scan_hide_bar_id", None)
        if bar_tid is not None:
            GLib.source_remove(bar_tid)
            self._scan_hide_bar_id = None
        lbl_tid = getattr(self, "_scan_hide_lbl_id", None)
        if lbl_tid is not None:
            GLib.source_remove(lbl_tid)
            self._scan_hide_lbl_id = None

        # Mostrar línea azul sutil de progreso no obstructiva
        self.scan_progress_bar.set_fraction(0.0)
        self.scan_progress_bar.set_visible(True)

        if not silent:
            self.spinner.start()
            self.spinner.set_visible(True)
            self.scan_status_label.set_text(i18n.t("header.library_status_scanning"))
            self.scan_status_label.set_visible(True)
            self.btn_scan.set_sensitive(False)

        def _on_progress(current: int, total: int):
            if not self.scan_progress_bar.get_visible():
                self.scan_progress_bar.set_visible(True)
            if total > 0:
                fraction = min(1.0, max(0.0, current / total))
                self.scan_progress_bar.set_fraction(fraction)
            else:
                self.scan_progress_bar.pulse()

        def _hide_bar():
            self._scan_hide_bar_id = None
            self.scan_progress_bar.set_visible(False)
            return False

        def _hide_lbl():
            self._scan_hide_lbl_id = None
            self.scan_status_label.set_visible(False)
            return False

        def _on_finished(result: dict):
            self.spinner.stop()
            self.spinner.set_visible(False)
            if self.main_stack.get_visible_child_name() == "library":
                self.btn_scan.set_sensitive(True)

            self.scan_progress_bar.set_fraction(1.0)
            self._scan_hide_bar_id = GLib.timeout_add(700, _hide_bar)

            if not silent:
                self.scan_status_label.set_text(i18n.t("header.library_status_done"))
                self._scan_hide_lbl_id = GLib.timeout_add(3000, _hide_lbl)

            # Si se añadieron, actualizaron o eliminaron temas, refrescar la interfaz
            if result.get("added_or_updated", 0) > 0 or result.get("deleted", 0) > 0 or not quick:
                self.browser.refresh_artists()
                self.browser.refresh_albums()
                self.browser.refresh_tracks()

            if not self.inspector.current_track:
                first = self.browser.get_selected_or_first_track()
                if first:
                    self.inspector.set_track(first)

        self.scanner.start_scan(folders, quick=quick, on_finished=_on_finished, on_progress=_on_progress)

    def on_library_updated(self):
        """Llamado cuando las carpetas de biblioteca se modifican desde Preferencias."""
        self.browser.refresh_artists()
        self.browser.refresh_albums()
        self.browser.refresh_tracks()

    def _adjust_paned_position(self):
        """Mantiene el panel inspector acotado a ~340px al redimensionar o maximizar."""
        w = self.get_width()
        if w > 650:
            target_pos = max(400, w - 340)
            self.paned.set_position(target_pos)
            log.debug("Ajustada posición del Paned a %d (ancho ventana: %d)", target_pos, w)

    def _rebuild_menu(self):
        """Construye el menú de la aplicación con los textos traducidos."""
        menu = Gio.Menu()
        menu.append(i18n.t("menu.preferences"), "app.preferences")
        menu.append(i18n.t("menu.shortcuts"), "app.shortcuts")
        menu.append(i18n.t("menu.website"), "app.website")
        menu.append(i18n.t("menu.donate"), "app.donate")
        menu.append(i18n.t("menu.about"), "app.about")
        self.menu_btn.set_menu_model(menu)

    def _on_language_changed(self, lang: str):
        """Actualiza tooltips, búsqueda y menú al cambiar el idioma en caliente."""
        self.cfg["language"] = lang
        self.btn_scan.set_tooltip_text(i18n.t("header.scan_library"))
        self.btn_search.set_tooltip_text(i18n.t("header.search_tooltip"))
        self._update_theme_button_ui()
        self.btn_mini_player.set_tooltip_text(i18n.t("header.mini_player"))
        self.btn_fullscreen.set_tooltip_text(i18n.t("header.super_player"))
        self.btn_view_library.set_label(i18n.t("nav.library"))
        self.btn_view_library.set_tooltip_text(i18n.t("nav.library_tooltip"))
        self.btn_view_qobuz.set_label(i18n.t("nav.qobuz"))
        self.btn_view_qobuz.set_tooltip_text(i18n.t("nav.qobuz_tooltip"))
        self.btn_view_tidal.set_label(i18n.t("nav.tidal"))
        self.btn_view_tidal.set_tooltip_text(i18n.t("nav.tidal_tooltip"))
        if self.btn_view_spotify:
            self.btn_view_spotify.set_label(i18n.t("nav.spotify"))
            self.btn_view_spotify.set_tooltip_text(i18n.t("nav.spotify_tooltip"))
        if self.spotify_view:
            self.spotify_view.refresh_i18n()
        if self.btn_view_roon:
            self.btn_view_roon.set_label(i18n.t("nav.roon"))
            self.btn_view_roon.set_tooltip_text(i18n.t("nav.roon_tooltip"))
        if self.roon_view:
            self.roon_view.refresh_i18n()
        self.search_entry.set_placeholder_text(i18n.t("header.search_placeholder"))
        self._rebuild_menu()
        self._update_output_status()
        self.browser.refresh_i18n()

    def apply_streaming_services(self):
        """Muestra u oculta las pestañas de Qobuz, TIDAL, Spotify y Roon según configuración."""
        qobuz_on = bool(self.cfg.get("qobuz_enabled", True))
        tidal_on = TIDAL_AVAILABLE and self.tidal_view is not None and bool(self.cfg.get("tidal_enabled", False))
        spotify_on = SPOTIFY_AVAILABLE and self.spotify_view is not None and bool(self.cfg.get("spotify_enabled", True))
        roon_on = ROON_AVAILABLE and self.roon_view is not None and bool(self.cfg.get("roon_enabled", True))

        self.btn_view_qobuz.set_visible(qobuz_on)
        self.btn_view_tidal.set_visible(tidal_on)
        if self.btn_view_spotify:
            self.btn_view_spotify.set_visible(spotify_on)
        if self.btn_view_roon:
            self.btn_view_roon.set_visible(roon_on)

        if self.roon_client is not None:
            if not roon_on:
                self.roon_client.bridge.stop()
            elif self.roon_client.host and not self.roon_client.bridge.connected:
                self.roon_client.bridge.start(self.roon_client.host, self.roon_client.slimproto_port)

        # Solo queda la biblioteca: el selector de pestañas sobra
        self.view_switcher_box.set_visible(qobuz_on or tidal_on or spotify_on or roon_on)
        current = self.main_stack.get_visible_child_name()
        if (
            (current == "qobuz" and not qobuz_on)
            or (current == "tidal" and not tidal_on)
            or (current == "spotify" and not spotify_on)
            or (current == "roon" and not roon_on)
        ):
            self.btn_view_library.set_active(True)  # Se estaba viendo el servicio desactivado
        else:
            last_view = self.cfg.get("last_view", "library")
            if last_view == "roon" and roon_on and self.btn_view_roon and not self.btn_view_roon.get_active():
                self.btn_view_roon.set_active(True)
            elif last_view == "spotify" and spotify_on and self.btn_view_spotify and not self.btn_view_spotify.get_active():
                self.btn_view_spotify.set_active(True)
            elif last_view == "tidal" and tidal_on and not self.btn_view_tidal.get_active():
                self.btn_view_tidal.set_active(True)
            elif last_view == "qobuz" and qobuz_on and not self.btn_view_qobuz.get_active():
                self.btn_view_qobuz.set_active(True)

    def _is_spotify_context(self, track: AudioTrack | None = None) -> bool:
        """True si estamos en la pestaña de Spotify o si la pista en reproducción es de Spotify."""
        if hasattr(self, "main_stack") and self.main_stack.get_visible_child_name() == "spotify":
            return True
        t = track or getattr(self.engine, "current_track", None)
        return bool(t and (getattr(t, "stream_service", "") == "spotify" or getattr(t, "format_name", "") == "Spotify"))

    def _sync_exclusive_for_context(self, track: AudioTrack | None = None):
        """Desactiva Bit-Perfect y dispositivos remotos UPnP en Spotify; restaura al salir."""
        is_spotify = self._is_spotify_context(track)
        dev_id = self.engine.device_id
        saved_dev_id = self.cfg.get("audio_device_id", "default")

        if is_spotify:
            if dev_id.startswith(upnp.REMOTE_PREFIX):
                log.info("Dispositivo remoto no compatible con Spotify: cambiando temporalmente a salida del sistema")
                self.engine.set_output("default", False)
            elif self.engine.exclusive:
                log.info("Bit-Perfect ajustado según vista/pista -> False")
                self.engine.set_exclusive(False)
        else:
            if (
                saved_dev_id.startswith(upnp.REMOTE_PREFIX)
                and dev_id != saved_dev_id
                and upnp.find_known_device(saved_dev_id) is not None
            ):
                log.info("Restaurando dispositivo remoto tras salir de Spotify: %s", saved_dev_id)
                self.engine.set_output(saved_dev_id, False)
            else:
                desired = dev_id != "default" and is_device_exclusive_enabled(self.cfg, dev_id)
                if self.engine.exclusive != desired:
                    log.info("Bit-Perfect ajustado según vista/pista -> %s", desired)
                    self.engine.set_exclusive(desired)

        if hasattr(self, "inspector") and hasattr(self, "player_bar"):
            self._update_output_status()

    def _on_view_mode_toggled(self, btn: Gtk.ToggleButton):
        """Conmuta la vista entre la biblioteca local y los servicios de streaming."""
        if not btn.get_active():
            return
        if btn is self.btn_view_library:
            self.main_stack.set_visible_child_name("library")
            self.btn_scan.set_sensitive(not self.scanner.is_scanning)
            self.btn_search.set_sensitive(True)
            self.search_bar.set_key_capture_widget(self)
            self.cfg["last_view"] = "library"
            save_config(self.cfg)
            self._sync_exclusive_for_context()
        elif (
            btn is self.btn_view_qobuz
            or btn is self.btn_view_tidal
            or (self.btn_view_spotify and btn is self.btn_view_spotify)
            or (self.btn_view_roon and btn is self.btn_view_roon)
        ):
            if btn is self.btn_view_qobuz:
                view_name = "qobuz"
            elif btn is self.btn_view_tidal:
                view_name = "tidal"
            elif self.btn_view_roon and btn is self.btn_view_roon:
                view_name = "roon"
            else:
                view_name = "spotify"
            self.main_stack.set_visible_child_name(view_name)
            self.btn_scan.set_sensitive(False)
            self.btn_search.set_active(False)
            self.btn_search.set_sensitive(False)
            self.search_bar.set_key_capture_widget(None)
            self.cfg["last_view"] = view_name
            save_config(self.cfg)
            self._sync_exclusive_for_context()

    def _toggle_theme(self):
        """Alterna entre tema claro y oscuro al pulsar el botón de la cabecera."""
        style_manager = Adw.StyleManager.get_default()
        is_dark = style_manager.get_dark() if style_manager else True
        new_theme = "light" if is_dark else "dark"
        self.cfg["theme"] = new_theme
        save_config(self.cfg)
        apply_theme(new_theme)
        self._update_theme_button_ui()

    def _update_theme_button_ui(self):
        """Actualiza el icono y tooltip del botón de tema según el modo activo."""
        if not hasattr(self, "btn_theme"):
            return
        style_manager = Adw.StyleManager.get_default()
        is_dark = style_manager.get_dark() if style_manager else True
        if is_dark:
            self.btn_theme.set_icon_name("weather-clear-symbolic")
            self.btn_theme.set_tooltip_text(i18n.t("header.theme_to_light"))
        else:
            self.btn_theme.set_icon_name("weather-clear-night-symbolic")
            self.btn_theme.set_tooltip_text(i18n.t("header.theme_to_dark"))

    def _setup_actions_and_shortcuts(self):
        action_dev = Gio.SimpleAction.new("select_device", None)
        action_dev.connect("activate", lambda *_: self._open_device_dialog())
        self.add_action(action_dev)

        key_controller = Gtk.EventControllerKey()
        key_controller.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_controller)

    def _on_key_pressed(self, _controller, keyval, _keycode, state) -> bool:
        if keyval == Gdk.KEY_F11:
            log.debug("Atajo teclado: F11 -> super player a pantalla completa")
            self._open_super_player()
            return True
        if keyval == Gdk.KEY_Escape and self.cover_popup.is_open:
            self.cover_popup.close()
            return True
        if handle_playback_key(self, self, keyval, state):
            return True
        if keyval in (Gdk.KEY_r, Gdk.KEY_R) and (state & Gdk.ModifierType.CONTROL_MASK):
            log.debug("Atajo teclado: Ctrl+R -> escanear biblioteca")
            self._trigger_library_scan(quick=True, silent=False)
            return True
        if keyval in (Gdk.KEY_f, Gdk.KEY_F) and (state & Gdk.ModifierType.CONTROL_MASK):
            log.debug("Atajo teclado: Ctrl+F -> activar búsqueda")
            visible_view = self.main_stack.get_visible_child_name()
            if visible_view == "qobuz" and self.qobuz_view and hasattr(self.qobuz_view, "search_entry"):
                self.qobuz_view.search_entry.grab_focus()
                return True
            if visible_view == "tidal" and self.tidal_view and hasattr(self.tidal_view, "search_entry"):
                self.tidal_view.search_entry.grab_focus()
                return True
            if visible_view == "spotify" and getattr(self, "spotify_view", None) and hasattr(self.spotify_view, "search_entry"):
                self.spotify_view.search_entry.grab_focus()
                return True
            if visible_view == "roon" and getattr(self, "roon_view", None) and hasattr(self.roon_view, "search_entry"):
                self.roon_view.search_entry.grab_focus()
                return True
            self.btn_search.set_active(not self.btn_search.get_active())
            if self.btn_search.get_active():
                self.search_entry.grab_focus()
            return True
        return False

    # -------------------------------------------------------------------------
    # Acciones de los atajos de teclado (ver ui/shortcuts.py)
    # -------------------------------------------------------------------------
    def shortcut_handlers(self) -> dict:
        return {
            "view-main": self.show_main_view,
            "view-mini": self.show_mini_view,
            "view-super": self.show_super_view,
            "toggle-cover-mode": self.inspector.cycle_visualizer_mode,
            "show-cover": self._shortcut_show_cover,
            "shuffle": lambda: self.player_bar.shuffle_btn.set_active(not self.player_bar.shuffle_btn.get_active()),
            "repeat": self._cycle_repeat_mode,
            "mute": self.toggle_mute,
            "exclusive": lambda: self._on_exclusive_toggled(not self.engine.exclusive),
            "shortcuts": self.show_shortcuts,
        }

    def show_main_view(self):
        if self.mini_player and self.mini_player.get_visible():
            self.mini_player.restore_main_window()
        else:
            self.present()

    def show_mini_view(self):
        if self.mini_player and self.mini_player.get_visible():
            self.mini_player.present_mini_player()
        else:
            self._open_mini_player()

    def show_super_view(self):
        if self.mini_player and self.mini_player.get_visible():
            self.mini_player.present_super_player()
        else:
            self._open_super_player()

    def _shortcut_show_cover(self):
        # La portada a gran tamaño se superpone a la ventana principal
        if self.get_visible():
            self._toggle_cover_popup()

    def show_shortcuts(self):
        parent = self.mini_player if self.mini_player and self.mini_player.get_visible() else self
        build_shortcuts_dialog().present(parent)

    def seek_relative(self, delta: float):
        if self.engine.current_track:
            duration = self.engine.get_duration()
            target = max(0.0, self.engine.position + delta)
            self.engine.seek(min(target, duration - 0.5) if duration > 0 else target)

    def set_volume(self, value: float):
        """Ajusta el volumen desde un atajo, sincronizando los controles de todas las vistas."""
        if not self.engine.volume_adjustable:
            return  # Exclusivo en un DAC sin volumen por hardware: fijo a 0 dB
        value = max(0.0, min(1.0, value))
        self.player_bar.vol_scale.set_value(value)
        if self.mini_player:
            self.mini_player.super_vol_scale.set_value(value)

    def change_volume(self, delta: float):
        self.set_volume(self.engine.volume + delta)

    def toggle_mute(self):
        if self.engine.volume > 0.0:
            self._volume_before_mute = self.engine.volume
            self.set_volume(0.0)
        else:
            self.set_volume(getattr(self, "_volume_before_mute", 0.8) or 0.8)

    def _toggle_fullscreen(self):
        """Alterna el modo de pantalla completa de la ventana principal."""
        if self.is_fullscreen():
            self.unfullscreen()
        else:
            self.fullscreen()

    def _on_fullscreen_changed(self, *_):
        """Actualiza icono y tooltip del botón de pantalla completa."""
        if self.is_fullscreen():
            self.btn_fullscreen.set_icon_name("view-restore-symbolic")
            self.btn_fullscreen.set_tooltip_text(i18n.t("header.unfullscreen"))
        else:
            self.btn_fullscreen.set_icon_name("view-fullscreen-symbolic")
            self.btn_fullscreen.set_tooltip_text(i18n.t("header.fullscreen"))

    def _is_playing_roon_bridge(self) -> bool:
        return bool(self.engine.current_track and getattr(self.engine.current_track, "stream_service", "") == "roon")

    def _toggle_play_pause(self):
        """Alterna reproducción y pausa. Si no hay pista activa, arranca la pista restaurada o la primera disponible."""
        if self._is_playing_roon_bridge() and self.roon_client and self.roon_client.control_bridge("playpause"):
            return
        if not self.engine.current_track:
            if self._restored_stream_track is not None:
                rt = self._restored_stream_track
                self._restored_stream_track = None
                svc = getattr(rt, "stream_service", "")
                if svc == "roon":
                    if self.roon_client:
                        z = self.roon_client.get_myflac_zone() or {}
                        if z.get("state") == "paused" and self.roon_client.control_bridge("play"):
                            return
                    nav = self._restored_roon_nav_id or (
                        str(self.roon_view.selected_album.id).removeprefix("playlist:")
                        if self.roon_view and self.roon_view.selected_album
                        else ""
                    )
                    if nav and self.roon_view:
                        mode = "play_from_here" if self._restored_roon_nav_id else "play_now"
                        self.roon_view._dispatch_roon_play(nav, mode=mode)
                        return
                    if self.roon_client and self.roon_client.control_bridge("playpause"):
                        return
                else:
                    self._on_track_activated(rt)
                    return
            if (
                self.main_stack.get_visible_child_name() == "roon"
                and self.roon_client
                and self.roon_client.control_bridge("playpause")
            ):
                return
            track = self.browser.get_selected_or_first_track()
            if track:
                log.info("Play accionado sin pista activa -> iniciando: '%s'", track.title)
                self.browser.set_current_playing_track(track)
                self._on_user_track_activated(track)
                return
            else:
                log.info("Play accionado pero no hay pistas cargadas en la lista")
                return
        self.engine.toggle_play_pause()

    def _on_user_track_activated(self, track: AudioTrack):
        """El usuario elige una pista: lo que quedaba del álbum que sonaba antes sale de la cola."""
        self._restored_stream_track = None
        context = [t for t in self.play_queue if getattr(t, "_from_context", False)]
        if context:
            log.info("Descartadas %d pistas pendientes del álbum anterior", len(context))
            self.play_queue = [t for t in self.play_queue if not getattr(t, "_from_context", False)]
            self.player_bar.update_queue(self.play_queue)
        self._on_track_activated(track)

    def _on_track_activated(self, track: AudioTrack):
        log.info("Pista activada: '%s' - '%s'", track.artist, track.title)
        self._restored_stream_track = None
        if self._is_playing_roon_bridge() and getattr(track, "stream_service", "") != "roon" and self.roon_client:
            self.roon_client._active_roon_track = None
            self.roon_client.control_bridge("pause")
        if track.needs_stream_url():
            # Las URL firmadas de streaming caducan: se pide una nueva fuera del hilo de la interfaz
            self._pending_activation = track

            def resolve_worker():
                try:
                    track.resolve_stream()
                    error = ""
                except Exception as e:
                    log.error("No se pudo obtener la URL de streaming de '%s': %s", track.title, e)
                    error = str(e)

                def on_resolved():
                    if self._pending_activation is not track:
                        return False
                    if error:
                        self._pending_activation = None
                        if self.engine.current_track is None:
                            self._restored_stream_track = track
                        self._on_playback_error(i18n.t(f"{track.stream_service}.err.stream_unavailable", title=track.title, error=error))
                    else:
                        self._on_track_activated(track)
                    return False

                GLib.idle_add(on_resolved)

            threading.Thread(target=resolve_worker, daemon=True, name="stream-resolve").start()
            return
        if track.stream_is_sample:
            key = {"FULL_REQUIRES_HIGHER_ACCESS_TIER": "tidal.sample_app_tier",
                   "FULL_REQUIRES_PURCHASE": "tidal.sample_purchase"}.get(track.stream_preview_reason,
                                                                         f"{track.stream_service}.sample_only")
            self._on_playback_error(i18n.t(key, title=track.title))

        if not track.cover_loaded:
            # La portada se lee en otro hilo: en una unidad de red puede tardar segundos y la
            # ventana no debe congelarse. Si mientras tanto se elige otra pista, esta se descarta.
            self._pending_activation = track
            self.browser.set_current_playing_track(track, is_paused=False)
            track.load_cover_async(lambda: self._pending_activation is track and self._on_track_activated(track))
            return
        self._pending_activation = None
        self._sync_exclusive_for_context(track)
        self.browser.set_current_playing_track(track, is_paused=False)
        self.inspector.set_track(track)
        self.player_bar.set_track(track)
        if self.mini_player:
            self.mini_player.set_track(track)
        resume_pos = float(getattr(track, "_saved_position", 0.0) or 0.0)
        track._saved_position = 0.0
        if resume_pos > 2.0 and (not track.duration or resume_pos + 3.0 < track.duration):
            self.engine.load_track(track, play_now=True, initial_position=resume_pos)
        else:
            self.engine.load_track(track, play_now=True)
        self._prepare_gapless_next()
        self._update_output_status()

    # -------------------------------------------------------------------------
    # Receptor Bit-Perfect Roon Bridge (SlimProto -> AudioEngine)
    # -------------------------------------------------------------------------
    def _on_roon_bridge_track(self, track: AudioTrack, gapless: bool):
        """Recibe un flujo entrante desde el servidor Roon hacia el receptor Roon Bridge (SlimProto)."""
        if not bool(self.cfg.get("roon_enabled", True)):
            return
        self._pending_activation = None
        self._restored_stream_track = None
        if gapless and self._is_playing_roon_bridge() and self.engine.state == PlaybackState.PLAYING:
            log.info("Encadenando siguiente pista gapless desde Roon Bridge: '%s'", track.title)
            track.load_cover_async()
            self.engine.queue_next_track(track)
            return

        log.info("Iniciando stream Roon Bridge en AudioEngine: '%s' - '%s' (%s)", track.artist, track.title, track.badge_text)
        self._sync_exclusive_for_context(track)
        self.browser.set_current_playing_track(track, is_paused=False)
        self.inspector.set_track(track)
        self.player_bar.set_track(track)
        if self.mini_player:
            self.mini_player.set_track(track)
        self.engine.load_track(track, play_now=True)
        self._update_output_status()

    def _on_roon_bridge_metadata(self, info: dict):
        """Actualiza título, artista, álbum, duración y carátula cuando Roon notifica cambios en now_playing."""
        track = info.get("track")
        if track is None or self.engine.current_track is not track:
            return
        self.engine.renotify_track_changed()

    def _on_roon_bridge_pause(self):
        if self._is_playing_roon_bridge() and self.engine.state == PlaybackState.PLAYING:
            self.engine.pause()

    def _on_roon_bridge_resume(self):
        if self._is_playing_roon_bridge() and self.engine.state == PlaybackState.PAUSED:
            self.engine.play()

    def _on_roon_bridge_stop(self):
        if self._is_playing_roon_bridge():
            self.engine.stop()

    def _on_engine_track_changed(self, track: AudioTrack):
        """Notificado cuando cambia la pista en reproducción (incluyendo encadenamiento gapless)."""
        self._restored_stream_track = None
        if self.play_queue and self.play_queue[0] is track:
            # Encadenada sin pausa desde la cola: ya no es la siguiente
            self.play_queue.pop(0)
            self.player_bar.update_queue(self.play_queue)
        if not track.cover_loaded:
            # Normalmente ya está precargada; si no, la interfaz se refresca cuando llegue
            track.load_cover_async(lambda: self.engine.current_track is track and self.engine.renotify_track_changed())
        is_paused = (self.engine.state == PlaybackState.PAUSED)
        self.browser.set_current_playing_track(track, is_paused=is_paused)
        for view in (
            getattr(self, "qobuz_view", None),
            getattr(self, "tidal_view", None),
            getattr(self, "spotify_view", None),
            getattr(self, "roon_view", None),
        ):
            if view is not None:
                view.set_playing_track(track, self.engine.state == PlaybackState.PLAYING, is_paused)
        self.inspector.set_track(track)
        self.player_bar.set_track(track)
        self.library_backdrop.set_artist(track.artist)
        # Precargar la portada en alta resolución para que el zoom de portada sea inmediato
        HiResCoverService.get_default().prefetch(track)
        # Las fichas (Wikipedia y Discogs) se precargan si la pista sigue sonando unos segundos:
        # así no se gastan peticiones al saltar de canción en canción
        GLib.timeout_add_seconds(INFO_PREFETCH_DELAY, self._prefetch_info, track)
        if self.mini_player:
            self.mini_player.set_track(track)
        self._prepare_gapless_next()
        self._update_output_status()
        self._save_session_state()
        save_config(self.cfg)

    def _prefetch_info(self, track: AudioTrack) -> bool:
        if self.engine.current_track is track:
            MusicInfoService.get_default().prefetch(track, i18n.get_language())
        return False

    def _on_play_next_queue(self, track: AudioTrack):
        """Inserta la pista al principio de la cola para ser la siguiente en reproducir."""
        log.info("Pista insertada como siguiente en la cola: '%s'", track.title)
        self.play_queue.insert(0, track)
        self.player_bar.update_queue(self.play_queue)
        self._prepare_gapless_next()

    def _on_add_to_queue(self, track: AudioTrack):
        """Añade la pista al final de la cola de reproducción."""
        log.info("Pista añadida a la cola: '%s'", track.title)
        self.play_queue.append(track)
        self.player_bar.update_queue(self.play_queue)
        self._prepare_gapless_next()

    def _on_remove_from_queue(self, index: int):
        """Elimina una pista específica de la cola."""
        if 0 <= index < len(self.play_queue):
            removed = self.play_queue.pop(index)
            log.info("Pista eliminada de la cola: '%s'", removed.title)
            self.player_bar.update_queue(self.play_queue)
            self._prepare_gapless_next()

    def _on_clear_queue(self):
        """Vacía toda la cola de reproducción."""
        log.info("Vaciando cola de reproducción (%d pistas)", len(self.play_queue))
        self.play_queue.clear()
        self.player_bar.update_queue(self.play_queue)
        self._prepare_gapless_next()

    def _next_candidate(self) -> AudioTrack | None:
        """Siguiente pista: repetición de una pista, luego la cola, y luego la biblioteca."""
        current = self.engine.current_track
        if current is not None and getattr(current, "stream_service", "") == "roon":
            return None
        repeat = self.cfg.get("repeat_mode", "none")
        if repeat == "one" and current is not None:
            return current
        if self.play_queue:
            return self.play_queue[0]
        if current is not None and current.is_stream:
            return None  # Al acabar el álbum de streaming no se salta a la biblioteca local
        shuffle = self.cfg.get("shuffle", False)
        return self.browser.get_next_track(shuffle=shuffle, repeat_mode=repeat)

    def _prepare_gapless_next(self):
        if self._is_playing_roon_bridge():
            return
        nxt = self._next_candidate()
        if nxt is not None and nxt.needs_stream_url():
            # Se encadena cuando tenga URL; mientras tanto no queda encadenada ninguna otra
            self.engine.queue_next_track(None)

            def resolve_worker():
                try:
                    nxt.resolve_stream()
                except Exception as e:
                    log.warning("No se pudo preparar el stream de la siguiente pista: %s", e)
                    return

                def apply():
                    if self._next_candidate() is nxt:
                        nxt.load_cover_async()
                        self.engine.queue_next_track(nxt)
                    return False

                GLib.idle_add(apply)

            threading.Thread(target=resolve_worker, daemon=True, name="stream-prefetch").start()
            return
        if nxt is not None:
            nxt.load_cover_async()  # Lista antes del cambio gapless, sin leer la red en el hilo principal
        self.engine.queue_next_track(nxt)

    def _on_play_tracks(self, tracks: list[AudioTrack]):
        """Reproduce una lista (p. ej. un álbum de Qobuz desde una pista): sustituye la cola."""
        if not tracks:
            return
        for t in tracks[1:]:
            t._from_context = True  # Resto del álbum: se descarta si luego se elige otra pista
        self.play_queue = [t for t in self.play_queue if not getattr(t, "_from_context", False)] + list(tracks[1:])
        self.player_bar.update_queue(self.play_queue)
        self._on_track_activated(tracks[0])

    def _play_next(self):
        if self._is_playing_roon_bridge() and not self.play_queue:
            if self.roon_client and self.roon_client.control_bridge("next"):
                return
        if self.play_queue:
            nxt = self.play_queue.pop(0)
            self.player_bar.update_queue(self.play_queue)
            log.info("Reproduciendo siguiente pista de la cola: '%s'", nxt.title)
            self._on_track_activated(nxt)
            return

        nxt = self._next_candidate()
        if nxt:
            log.info("Avanzando a siguiente pista: '%s'", nxt.title)
            self._on_track_activated(nxt)
        else:
            log.info("Fin de la lista de reproducción alcanzado")

    def _play_previous(self):
        if self._is_playing_roon_bridge():
            if self.engine.position <= 3.0 and self.roon_client and self.roon_client.control_bridge("previous"):
                return
            self.engine.seek(0.0)
            return
        current = self.engine.current_track
        if current is not None and (getattr(current, "is_stream", False) or self.engine.position > 3.0):
            self.engine.seek(0.0)
            return
        prev = self.browser.get_previous_track()
        if prev:
            log.info("Retrocediendo a pista anterior: '%s'", prev.title)
            self._on_user_track_activated(prev)

    def _on_track_finished(self):
        log.debug("Evento de pista finalizada recibido en MainWindow")
        if self._is_playing_roon_bridge():
            if self.roon_client is not None:
                self.roon_client.bridge.notify_track_ended()
            return
        GLib.idle_add(self._play_next)

    def _on_playback_error(self, err_msg: str):
        log.error("Aviso de error en reproducción: %s", err_msg)
        toast = Adw.Toast.new(err_msg)
        toast.set_timeout(6)
        self.toast_overlay.add_toast(toast)

    def _on_engine_state_changed(self, state: PlaybackState):
        self._update_output_status()
        is_playing = (state == PlaybackState.PLAYING)
        is_paused = (state == PlaybackState.PAUSED)
        self.browser.update_playback_state(
            is_playing=is_playing or is_paused,
            is_paused=is_paused,
        )
        for view in (
            getattr(self, "qobuz_view", None),
            getattr(self, "tidal_view", None),
            getattr(self, "spotify_view", None),
            getattr(self, "roon_view", None),
        ):
            if view is not None:
                view.set_playing_track(self.engine.current_track, is_playing, is_paused)

        # Inhibidor de suspensión del sistema mientras reproduce
        app = self.get_application()
        if app:
            if is_playing and self._inhibit_cookie == 0:
                try:
                    self._inhibit_cookie = app.inhibit(
                        self,
                        Gtk.ApplicationInhibitFlags.SUSPEND | Gtk.ApplicationInhibitFlags.IDLE,
                        "Reproduciendo audio Hi-Fi en MyFlac",
                    )
                    log.info("Inhibidor de suspensión activado (cookie=%d)", self._inhibit_cookie)
                except Exception as e:
                    log.warning("No se pudo activar inhibidor de suspensión: %s", e)
            elif not is_playing and self._inhibit_cookie != 0:
                try:
                    app.uninhibit(self._inhibit_cookie)
                    log.info("Inhibidor de suspensión liberado (cookie=%d)", self._inhibit_cookie)
                except Exception as e:
                    log.warning("Error liberando inhibidor de suspensión: %s", e)
                self._inhibit_cookie = 0

    def _update_output_status(self):
        dev = self.engine.hw_device or find_device_by_id(self.engine.device_id) \
            or get_default_device(self.engine.device_id)
        info = {
            "device_name": dev.name,
            "is_playing": self.engine.state == PlaybackState.PLAYING,
            "is_paused": self.engine.state == PlaybackState.PAUSED,
        }
        self.inspector.update_dac_status(info)
        self.player_bar.update_active_device()

    def _apply_repeat_ui(self, mode: str):
        icons = {
            "none": "media-playlist-repeat-symbolic",
            "all": "media-playlist-repeat-symbolic",
            "one": "media-playlist-repeat-song-symbolic",
        }
        icon_name = icons.get(mode, "media-playlist-repeat-symbolic")
        for btn in (
            self.player_bar.repeat_btn,
            getattr(self.mini_player, "mini_repeat_btn", None) if self.mini_player else None,
            getattr(self.mini_player, "super_repeat_btn", None) if self.mini_player else None,
        ):
            if btn is not None:
                btn.set_icon_name(icon_name)
                if mode != "none":
                    btn.add_css_class("accent")
                else:
                    btn.remove_css_class("accent")

    def _apply_shuffle_ui(self, active: bool):
        if self.player_bar.shuffle_btn.get_active() != active:
            self.player_bar.shuffle_btn.set_active(active)
        if active:
            self.player_bar.shuffle_btn.add_css_class("accent")
        else:
            self.player_bar.shuffle_btn.remove_css_class("accent")
        if self.mini_player is not None:
            for btn in (self.mini_player.mini_shuffle_btn, self.mini_player.super_shuffle_btn):
                if btn.get_active() != active:
                    btn.set_active(active)
                if active:
                    btn.add_css_class("accent")
                else:
                    btn.remove_css_class("accent")

    def set_repeat_mode(self, mode: str):
        """Establece el modo de repetición y actualiza la UI y MPRIS."""
        self.cfg["repeat_mode"] = mode
        save_config(self.cfg)
        self._apply_repeat_ui(mode)
        self._prepare_gapless_next()
        if hasattr(self, "mpris"):
            mpris_val = "Track" if mode == "one" else ("Playlist" if mode == "all" else "None")
            self.mpris.notify_property_changed({"LoopStatus": GLib.Variant("s", mpris_val)})

    def set_shuffle(self, active: bool):
        """Establece el modo aleatorio y actualiza la UI y MPRIS."""
        self.cfg["shuffle"] = active
        save_config(self.cfg)
        self._apply_shuffle_ui(active)
        self._prepare_gapless_next()
        if hasattr(self, "mpris"):
            self.mpris.notify_property_changed({"Shuffle": GLib.Variant("b", active)})

    def _cycle_repeat_mode(self):
        curr = self.cfg.get("repeat_mode", "none")
        modes = ["none", "all", "one"]
        nxt_mode = modes[(modes.index(curr) + 1) % len(modes)]
        log.info("Ciclo de modo repetición: %s -> %s", curr, nxt_mode)
        self.set_repeat_mode(nxt_mode)

    def _on_shuffle_toggled(self, active: bool):
        log.info("Modo aleatorio (shuffle) cambiado a: %s", active)
        self.set_shuffle(active)

    def _open_device_dialog(self):
        log.info("Abriendo diálogo de selección de dispositivo de salida")
        dlg = DeviceSelectionDialog(
            current_device_id=self.engine.device_id,
            on_device_selected=self._on_device_selected,
            parent=self,
            network_allowed=not self._is_spotify_context(),
        )
        dlg.present()

    def _restore_remote_output(self, dev_id: str):
        """Busca en segundo plano el dispositivo de red usado en la sesión anterior y vuelve a él."""
        def worker():
            for _ in range(4):
                upnp.discover()
                if upnp.find_known_device(dev_id) is not None:
                    break
                time.sleep(1.0)
            GLib.idle_add(apply)

        def apply():
            if upnp.find_known_device(dev_id) is not None:
                log.info("Restaurando salida de red: %s", dev_id)
                self.engine.set_output(dev_id, False)
                self._update_output_status()
            else:
                name = dev_id.removeprefix(upnp.REMOTE_PREFIX)
                self._on_playback_error(i18n.t("devices.network_not_found", name=name))
            return False

        threading.Thread(target=worker, daemon=True, name="upnp-restore").start()

    def _on_device_selected(self, dev: AudioDevice | str):
        dev_id = dev if isinstance(dev, str) else dev.id
        if self._is_spotify_context() and dev_id.startswith(upnp.REMOTE_PREFIX):
            log.info("Dispositivo remoto [%s] bloqueado en contexto Spotify", dev_id)
            return
        log.info("Usuario seleccionó dispositivo: [%s]", dev_id)
        is_ex = dev_id != "default" and is_device_exclusive_enabled(self.cfg, dev)
        self.cfg["audio_device_id"] = dev_id
        self.cfg["exclusive_mode"] = is_ex
        save_config(self.cfg)
        effective_ex = False if self._is_spotify_context() else is_ex
        # Un único cambio de salida: dispositivo y modo exclusivo a la vez
        self.engine.set_output(dev_id, effective_ex)
        self._update_output_status()

    def _on_device_exclusive_toggled(self, dev: AudioDevice, enabled: bool):
        if self._is_spotify_context() and enabled:
            return
        log.info("Usuario cambió bit-perfect en dispositivo '%s' a: %s", dev.name, enabled)
        set_device_exclusive_enabled(self.cfg, dev, enabled)
        curr_id = self.engine.device_id
        is_current = curr_id != "default" and base_node_name(dev.id) == base_node_name(curr_id)
        if is_current:
            self.cfg["exclusive_mode"] = enabled
            save_config(self.cfg)
            self.engine.set_exclusive(enabled)
            self._update_output_status()
        elif enabled:
            # Activar bit-perfect en un DAC no seleccionado lo selecciona
            self._on_device_selected(dev)
        else:
            save_config(self.cfg)

    def apply_backdrop_settings(self):
        """Aplica al instante los ajustes del fondo del artista desde Preferencias."""
        self.library_backdrop.set_enabled(self.cfg.get("backdrop_enabled", False))
        self.library_backdrop.set_intensity(self.cfg.get("backdrop_intensity", DEFAULT_INTENSITY))

    def _on_exclusive_toggled(self, enabled: bool):
        if self._is_spotify_context() and enabled:
            log.info("Bit-Perfect no disponible en Spotify")
            return
        log.info("Usuario cambió el modo exclusivo a: %s", enabled)
        if self.engine.device_id == "default" and enabled:
            log.warning("No se puede activar bit-perfect en salida por defecto")
            return
        set_device_exclusive_enabled(self.cfg, self.engine.device_id, enabled)
        self.cfg["exclusive_mode"] = enabled
        save_config(self.cfg)
        self.engine.set_exclusive(enabled)
        self._update_output_status()

    def _on_album_activate_from_inspector(self, album_name: str):
        """Disparado por doble clic en la etiqueta de álbum del inspector."""
        log.info("Activando álbum completo desde Inspector: '%s'", album_name)
        self.browser.select_album_and_play(album_name)

    def _navigate_for_playing_track(self, target: str):
        """Navega al artista ('artist') o disco ('album') de la pista en reproducción en su servicio."""
        track = self.engine.current_track or self._restored_stream_track
        if track is None:
            return
        if not getattr(track, "is_stream", False):
            if hasattr(self, "btn_view_library") and not self.btn_view_library.get_active():
                self.btn_view_library.set_active(True)
            if target == "artist" and track.artist:
                self.browser.select_artist(track.artist)
            elif target == "album" and track.album:
                self.browser.select_album(track.album, track.artist or "")
            return

        svc = getattr(track, "stream_service", "")
        btn_map = {
            "qobuz": getattr(self, "btn_view_qobuz", None),
            "tidal": getattr(self, "btn_view_tidal", None),
            "spotify": getattr(self, "btn_view_spotify", None),
            "roon": getattr(self, "btn_view_roon", None),
        }
        view_map = {
            "qobuz": getattr(self, "qobuz_view", None),
            "tidal": getattr(self, "tidal_view", None),
            "spotify": getattr(self, "spotify_view", None),
            "roon": getattr(self, "roon_view", None),
        }
        btn = btn_map.get(svc)
        view = view_map.get(svc)
        if btn is not None and btn.get_visible() and not btn.get_active():
            btn.set_active(True)
        if view is not None:
            if target == "artist":
                view.navigate_to_artist(track)
            elif target == "album":
                view.navigate_to_album(track)

    def _on_player_bar_artist_clicked(self):
        self._navigate_for_playing_track("artist")

    def _on_player_bar_album_clicked(self):
        self._navigate_for_playing_track("album")

    def _on_visualizer_mode_changed(self, mode: int):
        """Sincroniza el cambio de modo de osciloscopio del inspector con el mini-reproductor y configuración."""
        self.cfg["visualizer_mode"] = mode
        if hasattr(self, "player_bar") and self.player_bar:
            is_scope = (mode == 0) and self.cfg.get("oscilloscope_enabled", True)
            self.player_bar.set_bar_oscilloscope_enabled(is_scope)
        if self.mini_player:
            self.mini_player.set_visualizer_mode(mode, save=False)

    def _toggle_cover_popup(self):
        if self.cover_popup.is_open:
            self.cover_popup.close()
        elif not self.cover_popup.open_for_track(self.engine.current_track or self._restored_stream_track):
            log.info("La pista actual no tiene portada que mostrar a gran tamaño")

    def _open_mini_player(self):
        """Activa el modo Mini-Reproductor (500x500) y oculta la ventana principal."""
        log.info("Activando modo Mini-Reproductor y ocultando ventana principal")
        if self.mini_player is None:
            self.mini_player = MiniPlayerWindow(main_window=self, engine=self.engine)
            self._apply_repeat_ui(self.cfg.get("repeat_mode", "none"))
            self._apply_shuffle_ui(bool(self.cfg.get("shuffle", False)))
        self.mini_player.set_visualizer_mode(self.inspector.visualizer_mode, save=False)
        active = self.engine.current_track or self._restored_stream_track
        if active:
            self.mini_player.set_track(active)
        self.mini_player.present_mini_player()
        self.set_visible(False)

    def _open_super_player(self):
        """Activa el modo Super-Reproductor a pantalla completa y oculta la ventana principal."""
        log.info("Activando Super-Reproductor a pantalla completa y ocultando ventana principal")
        if self.mini_player is None:
            self.mini_player = MiniPlayerWindow(main_window=self, engine=self.engine)
            self._apply_repeat_ui(self.cfg.get("repeat_mode", "none"))
            self._apply_shuffle_ui(bool(self.cfg.get("shuffle", False)))
        self.mini_player.set_visualizer_mode(self.inspector.visualizer_mode, save=False)
        active = self.engine.current_track or self._restored_stream_track
        if active:
            self.mini_player.set_track(active)
        self.mini_player.present_super_player()
        self.set_visible(False)

    def _on_close_request(self, _window) -> bool:
        # Guardar siempre el estado actual completo de la sesión (servicio, álbum, pista y posición)
        self._save_session_state()
        if hasattr(self, "inspector") and self.inspector:
            self.cfg["visualizer_mode"] = self.inspector.visualizer_mode
        w, h = self.get_default_size()
        self.cfg["window_width"] = w
        self.cfg["window_height"] = h
        self.cfg["window_maximized"] = self.is_maximized()
        if self._split_moved_by_user and hasattr(self, "browser") and self.browser:
            self.cfg["browser_split_position"] = self.browser.v_paned.get_position()
        self.cfg["software_volume"] = self.engine.software_volume
        save_config(self.cfg)

        app = self.get_application()
        can_bg = getattr(app, "can_run_in_background", lambda: False)()
        if app and not getattr(app, "quitting", False) and can_bg:
            # Como Spotify: cerrar la ventana la oculta y la música sigue; se sale con "Salir"
            log.info("Ventana principal oculta; MyFlac sigue en la barra superior")
            if self.mini_player and self.mini_player.get_visible():
                self.mini_player.set_visible(False)
            self.set_visible(False)
            return True
        log.info("Cerrando aplicación...")
        # El icono de la barra superior y su ventanita no deben mantener viva la aplicación
        tray = getattr(self.get_application(), "tray", None)
        if tray is not None:
            tray.shutdown()
        if self.mini_player:
            try:
                self.mini_player.destroy_window()
            except Exception:
                pass
            self.mini_player = None
        self.scanner.stop()
        if self._inhibit_cookie != 0:
            app = self.get_application()
            if app:
                try:
                    app.uninhibit(self._inhibit_cookie)
                except Exception:
                    pass
            self._inhibit_cookie = 0
        if hasattr(self, "mpris"):
            self.mpris.stop()
        if getattr(self, "roon_client", None) is not None:
            self.roon_client.shutdown()
        self.engine.shutdown()
        log.info("Configuración final guardada. Adiós.")
        return False
