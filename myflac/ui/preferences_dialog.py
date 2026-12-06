"""Diálogo de preferencias de MyFlac (GTK4 / Libadwaita)."""
from __future__ import annotations

import os
from typing import Callable

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk

from ..config import ROON_AVAILABLE, SPOTIFY_AVAILABLE, TIDAL_AVAILABLE, save_config
from ..library.db import LibraryDB
from ..library.scanner import LibraryScanner
from ..logger import get_logger
from .. import i18n
from .backdrop import DEFAULT_INTENSITY, MAX_INTENSITY, MIN_INTENSITY
from .style import apply_theme, apply_ui_scale, set_theme_variant, variants_for

log = get_logger("ui.preferences")

LANG_CODES = ["es", "en", "ca"]
LANG_LABELS = ["Español", "English", "Català"]


class PreferencesDialog(Adw.PreferencesWindow):
    def __init__(
        self,
        cfg: dict,
        db: LibraryDB | None = None,
        scanner: LibraryScanner | None = None,
        on_config_changed: Callable[[dict], None] | None = None,
        on_library_updated: Callable[[], None] | None = None,
        parent=None,
    ):
        super().__init__()
        self.cfg = cfg
        self.db = db
        self.scanner = scanner
        self.on_config_changed = on_config_changed
        self.on_library_updated = on_library_updated

        self.set_title(i18n.t("prefs.title"))
        # Cada pestaña cabe entera sin desplazarse (General, Apariencia y Biblioteca)
        self.set_default_size(640, 600)
        self.set_modal(True)
        if parent:
            self.set_transient_for(parent)

        self._backdrop_save_id = 0
        self._build_ui()

        # Listener para actualizar el diálogo si cambia el idioma
        i18n.add_language_listener(self._on_language_changed)

    def _build_ui(self):
        # =====================================================================
        # PÁGINA 1: GENERAL
        # =====================================================================
        self.page_general = Adw.PreferencesPage()
        self.page_general.set_title(i18n.t("prefs.general"))
        self.page_general.set_icon_name("preferences-system-symbolic")

        # Grupo: Idioma de la interfaz
        self.group_lang = Adw.PreferencesGroup(title=i18n.t("prefs.language"))
        self.lang_row = Adw.ComboRow()
        self.lang_row.set_title(i18n.t("prefs.language"))
        self.lang_row.set_subtitle(i18n.t("prefs.language_desc"))
        self.lang_row.set_model(Gtk.StringList.new(LANG_LABELS))

        curr_lang = i18n.get_language()
        if curr_lang in LANG_CODES:
            self.lang_row.set_selected(LANG_CODES.index(curr_lang))
        else:
            self.lang_row.set_selected(0)

        self.lang_row.connect("notify::selected", self._on_lang_changed)
        self.group_lang.add(self.lang_row)
        self.page_general.add(self.group_lang)

        # Grupo: Comportamiento al cerrar
        self.group_behavior = Adw.PreferencesGroup(title=i18n.t("prefs.behavior_group"))
        self.close_tray_row = Adw.SwitchRow()
        self.close_tray_row.set_title(i18n.t("prefs.close_to_tray"))
        self.close_tray_row.set_subtitle(i18n.t("prefs.close_to_tray_desc"))
        self.close_tray_row.set_active(self.cfg.get("close_to_tray", True))
        self.close_tray_row.connect("notify::active", self._on_close_to_tray_changed)
        self.group_behavior.add(self.close_tray_row)
        self.page_general.add(self.group_behavior)

        # Grupo: Servicios de streaming (al desactivarlos desaparecen de la interfaz)
        self.group_streaming = Adw.PreferencesGroup(title=i18n.t("prefs.streaming_group"))
        self.btn_streaming_guide = Gtk.Button(label=i18n.t("service.setup_guide_short"))
        self.btn_streaming_guide.add_css_class("flat")
        self.btn_streaming_guide.set_valign(Gtk.Align.CENTER)
        self.btn_streaming_guide.set_tooltip_text(i18n.t("service.setup_guide_row_sub"))
        self.btn_streaming_guide.connect("clicked", lambda *_: i18n.open_service_guide("", self))
        self.group_streaming.set_header_suffix(self.btn_streaming_guide)

        self.qobuz_row = Adw.SwitchRow()
        self.qobuz_row.set_title("Qobuz")
        self.qobuz_row.set_subtitle(i18n.t("prefs.qobuz_desc"))
        self.qobuz_row.set_active(self.cfg.get("qobuz_enabled", True))
        self.qobuz_row.connect("notify::active", self._on_service_changed, "qobuz_enabled")
        self.group_streaming.add(self.qobuz_row)

        self.tidal_row = Adw.SwitchRow()
        self.tidal_row.set_title("TIDAL")
        if TIDAL_AVAILABLE:
            self.tidal_row.set_subtitle(i18n.t("prefs.tidal_desc"))
            self.tidal_row.set_active(self.cfg.get("tidal_enabled", False))
            self.tidal_row.connect("notify::active", self._on_service_changed, "tidal_enabled")
        else:
            # Aún no disponible: en gris y sin poder activarse
            self.tidal_row.set_subtitle(i18n.t("prefs.tidal_coming_soon"))
            self.tidal_row.set_active(False)
            self.tidal_row.set_sensitive(False)
        self.group_streaming.add(self.tidal_row)
        if SPOTIFY_AVAILABLE:
            self.spotify_row = Adw.SwitchRow()
            self.spotify_row.set_title("Spotify")
            self.spotify_row.set_subtitle(i18n.t("prefs.spotify_desc"))
            self.spotify_row.set_active(self.cfg.get("spotify_enabled", True))
            self.spotify_row.connect("notify::active", self._on_service_changed, "spotify_enabled")
            self.group_streaming.add(self.spotify_row)
        if ROON_AVAILABLE:
            self.roon_row = Adw.SwitchRow()
            self.roon_row.set_title("Roon")
            self.roon_row.set_subtitle(i18n.t("prefs.roon_desc"))
            self.roon_row.set_active(self.cfg.get("roon_enabled", True))
            self.roon_row.connect("notify::active", self._on_service_changed, "roon_enabled")
            self.group_streaming.add(self.roon_row)
        self.page_general.add(self.group_streaming)

        self.add(self.page_general)

        # =====================================================================
        # PÁGINA 2: APARIENCIA
        # =====================================================================
        self.page_appearance = Adw.PreferencesPage()
        self.page_appearance.set_title(i18n.t("prefs.appearance_page"))
        self.page_appearance.set_icon_name("applications-graphics-symbolic")

        # Grupo: Apariencia e Interfaz
        self.group_ui = Adw.PreferencesGroup(title=i18n.t("prefs.ui_group"))

        self.theme_row = Adw.ComboRow()
        self.theme_row.set_title(i18n.t("prefs.theme"))
        self._update_theme_model()

        curr_theme = self.cfg.get("theme", "system")
        if curr_theme == "light":
            self.theme_row.set_selected(1)
        elif curr_theme == "dark":
            self.theme_row.set_selected(2)
        else:
            self.theme_row.set_selected(0)

        self.theme_row.connect("notify::selected", self._on_theme_changed)
        self.group_ui.add(self.theme_row)

        # Tono del tema claro: se aplica al instante para compararlos en vivo
        # Tono: sus opciones son las del tema activo (claros u oscuros) y se aplican al instante
        self._tone_mode = ""
        self._tone_ids: list[str] = []
        self._tone_updating = False
        self.tone_row = Adw.ComboRow()
        self.tone_row.set_title(i18n.t("prefs.tone"))
        self.tone_row.connect("notify::selected", self._on_tone_changed)
        self.group_ui.add(self.tone_row)
        self._refresh_tone_row()
        # Con el tema "Sistema", las opciones cambian si el escritorio pasa de claro a oscuro
        self._dark_handler = Adw.StyleManager.get_default().connect(
            "notify::dark", lambda *_: self._refresh_tone_row())
        self.connect("close-request", self._on_close_request)

        self.scale_row = Adw.SpinRow.new_with_range(75, 150, 5)
        self.scale_row.set_title(i18n.t("prefs.scale"))
        self.scale_row.set_subtitle(i18n.t("prefs.scale_desc"))
        self.scale_row.set_value(float(self.cfg.get("ui_scale", 100)))
        self.scale_row.connect("notify::value", self._on_ui_scale_changed)
        self.group_ui.add(self.scale_row)

        self.oscilloscope_row = Adw.SwitchRow()
        self.oscilloscope_row.set_title(i18n.t("prefs.oscilloscope_enabled"))
        self.oscilloscope_row.set_subtitle(i18n.t("prefs.oscilloscope_desc"))
        self.oscilloscope_row.set_active(self.cfg.get("oscilloscope_enabled", True))
        self.oscilloscope_row.connect("notify::active", self._on_oscilloscope_changed)
        self.group_ui.add(self.oscilloscope_row)

        self.page_appearance.add(self.group_ui)

        # Grupo: Fondo del artista detrás de la biblioteca
        self.group_backdrop = Adw.PreferencesGroup(title=i18n.t("prefs.backdrop_group"))
        self.backdrop_row = Adw.SwitchRow()
        self.backdrop_row.set_title(i18n.t("prefs.backdrop_enabled"))
        self.backdrop_row.set_subtitle(i18n.t("prefs.backdrop_desc"))
        self.backdrop_row.set_active(self.cfg.get("backdrop_enabled", False))
        self.backdrop_row.connect("notify::active", self._on_backdrop_enabled_changed)
        self.group_backdrop.add(self.backdrop_row)

        self.backdrop_intensity_row = Adw.ActionRow()
        self.backdrop_intensity_row.set_title(i18n.t("prefs.backdrop_intensity"))
        self.backdrop_intensity_row.set_subtitle(i18n.t("prefs.backdrop_intensity_desc"))
        self.backdrop_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, MIN_INTENSITY, MAX_INTENSITY, 1
        )
        self.backdrop_scale.set_value(float(self.cfg.get("backdrop_intensity", DEFAULT_INTENSITY)))
        self.backdrop_scale.set_draw_value(True)
        self.backdrop_scale.set_value_pos(Gtk.PositionType.RIGHT)
        self.backdrop_scale.set_format_value_func(lambda _scale, value: f"{value:.0f} %")
        self.backdrop_scale.add_mark(DEFAULT_INTENSITY, Gtk.PositionType.BOTTOM, None)
        self.backdrop_scale.set_size_request(220, -1)
        self.backdrop_scale.set_valign(Gtk.Align.CENTER)
        self.backdrop_scale.connect("value-changed", self._on_backdrop_intensity_changed)
        self.backdrop_intensity_row.add_suffix(self.backdrop_scale)
        self.backdrop_intensity_row.set_sensitive(self.backdrop_row.get_active())
        self.group_backdrop.add(self.backdrop_intensity_row)

        self.page_appearance.add(self.group_backdrop)

        self.add(self.page_appearance)

        # =====================================================================
        # PÁGINA 3: BIBLIOTECA MUSICAL
        # =====================================================================
        self.page_library = Adw.PreferencesPage()
        self.page_library.set_title(i18n.t("prefs.library_page"))
        self.page_library.set_icon_name("folder-music-symbolic")

        # Grupo: Carpetas de la Biblioteca
        self.group_folders = Adw.PreferencesGroup(
            title=i18n.t("prefs.library_folders_group"),
            description=i18n.t("prefs.library_folders_desc"),
        )
        self._folder_rows: list[Adw.ActionRow] = []
        self._rebuild_folder_rows()
        self.page_library.add(self.group_folders)

        # Grupo: Mantenimiento y Escaneo
        self.group_maintenance = Adw.PreferencesGroup(
            title=i18n.t("prefs.maintenance_group")
        )

        # Fila Buscar temas nuevos
        self.row_scan = Adw.ActionRow()
        self.row_scan.set_title(i18n.t("prefs.scan_new"))
        self.row_scan.set_subtitle(i18n.t("prefs.scan_new_desc"))

        self.btn_scan = Gtk.Button()
        self.btn_scan.set_valign(Gtk.Align.CENTER)
        scan_content = Adw.ButtonContent()
        scan_content.set_icon_name("view-refresh-symbolic")
        scan_content.set_label(i18n.t("prefs.scan_btn"))
        self.btn_scan.set_child(scan_content)
        self.btn_scan.connect("clicked", lambda *_: self._on_scan_now_clicked())
        self.row_scan.add_suffix(self.btn_scan)
        self.group_maintenance.add(self.row_scan)

        # Fila Restablecer base de datos
        self.row_reset = Adw.ActionRow()
        self.row_reset.set_title(i18n.t("prefs.reset_db"))
        self.row_reset.set_subtitle(i18n.t("prefs.reset_db_desc"))

        self.btn_reset = Gtk.Button()
        self.btn_reset.set_valign(Gtk.Align.CENTER)
        self.btn_reset.add_css_class("destructive-action")
        reset_content = Adw.ButtonContent()
        reset_content.set_icon_name("edit-delete-symbolic")
        reset_content.set_label(i18n.t("prefs.reset_btn"))
        self.btn_reset.set_child(reset_content)
        self.btn_reset.connect("clicked", lambda *_: self._confirm_reset_database())
        self.row_reset.add_suffix(self.btn_reset)
        self.group_maintenance.add(self.row_reset)

        self.page_library.add(self.group_maintenance)
        self.add(self.page_library)

    def _rebuild_folder_rows(self):
        # Limpiar filas existentes del grupo de carpetas
        for row in self._folder_rows:
            self.group_folders.remove(row)
        self._folder_rows.clear()

        folders = self.cfg.get("library_folders", [])
        for folder_path in folders:
            row = Adw.ActionRow()
            row.set_title(folder_path)
            row.set_icon_name("folder-symbolic")

            btn_del = Gtk.Button()
            btn_del.set_icon_name("user-trash-symbolic")
            btn_del.add_css_class("flat")
            btn_del.set_valign(Gtk.Align.CENTER)
            btn_del.set_tooltip_text(i18n.t("prefs.remove_folder"))
            # Capturar folder_path de forma segura en lambda
            btn_del.connect("clicked", lambda *_, p=folder_path: self._remove_folder(p))
            row.add_suffix(btn_del)

            self.group_folders.add(row)
            self._folder_rows.append(row)

        # Fila para añadir nueva carpeta
        self.row_add_folder = Adw.ActionRow()
        self.row_add_folder.set_title(i18n.t("prefs.add_folder"))
        self.row_add_folder.set_icon_name("list-add-symbolic")
        self.row_add_folder.set_activatable(True)
        self.row_add_folder.connect("activated", lambda *_: self._choose_new_folder())

        btn_add = Gtk.Button()
        btn_add.set_icon_name("list-add-symbolic")
        btn_add.set_valign(Gtk.Align.CENTER)
        btn_add.add_css_class("flat")
        btn_add.connect("clicked", lambda *_: self._choose_new_folder())
        self.row_add_folder.add_suffix(btn_add)

        self.group_folders.add(self.row_add_folder)
        self._folder_rows.append(self.row_add_folder)

    def _choose_new_folder(self):
        dialog = Gtk.FileDialog.new()
        dialog.set_title(i18n.t("prefs.add_folder"))

        def on_selected(dlg: Gtk.FileDialog, res):
            try:
                gfile = dlg.select_folder_finish(res)
                if gfile:
                    path = gfile.get_path()
                    if path:
                        self._add_folder(path)
            except Exception as e:
                log.debug("Selección de carpeta cancelada: %s", e)

        dialog.select_folder(self, None, on_selected)

    def _add_folder(self, folder_path: str):
        folder_path = os.path.abspath(folder_path)
        folders = self.cfg.setdefault("library_folders", [])
        if folder_path not in folders:
            folders.append(folder_path)
            save_config(self.cfg)
            if self.db:
                self.db.add_library_folder(folder_path)
            self._rebuild_folder_rows()
            if self.scanner:
                self.scanner.start_scan([folder_path], quick=False, on_finished=self._on_scan_finished)
            elif self.on_library_updated:
                self.on_library_updated()

    def _remove_folder(self, folder_path: str):
        folders = self.cfg.get("library_folders", [])
        if folder_path in folders:
            folders.remove(folder_path)
            save_config(self.cfg)
            if self.db:
                self.db.remove_library_folder(folder_path)
            self._rebuild_folder_rows()
            if self.on_library_updated:
                self.on_library_updated()

    def _on_scan_now_clicked(self):
        folders = self.cfg.get("library_folders", [])
        if self.scanner and folders:
            if self.scanner.is_scanning:
                return
            self.btn_scan.set_sensitive(False)
            self.scanner.start_scan(folders, quick=True, on_finished=self._on_scan_finished)

    def _confirm_reset_database(self):
        dialog = Adw.MessageDialog.new(
            self,
            i18n.t("prefs.reset_confirm_title"),
            i18n.t("prefs.reset_confirm_msg"),
        )
        dialog.add_response("cancel", i18n.t("dialog.cancel"))
        dialog.add_response("reset", i18n.t("prefs.reset_btn"))
        dialog.set_response_appearance("reset", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")

        def on_response(_dlg, response_id):
            if response_id == "reset":
                self._do_reset_database()

        dialog.connect("response", on_response)
        dialog.present()

    def _do_reset_database(self):
        log.info("Restableciendo base de datos a petición del usuario")
        if self.scanner and self.scanner.is_scanning:
            self.scanner.stop()
        if self.db:
            self.db.clear_database()
        folders = self.cfg.get("library_folders", [])
        if self.scanner and folders:
            self.btn_scan.set_sensitive(False)
            self.scanner.start_scan(folders, quick=False, on_finished=self._on_scan_finished)
        elif self.on_library_updated:
            self.on_library_updated()

    def _on_scan_finished(self, _result: dict):
        self.btn_scan.set_sensitive(True)
        if self.on_library_updated:
            self.on_library_updated()

    def _active_tone_mode(self) -> str:
        theme = self.cfg.get("theme", "system")
        if theme in ("light", "dark"):
            return theme
        return "dark" if Adw.StyleManager.get_default().get_dark() else "light"

    def _refresh_tone_row(self, force: bool = False):
        """Rellena el desplegable con los tonos del tema activo y marca el guardado."""
        mode = self._active_tone_mode()
        if mode == self._tone_mode and not force:
            return
        self._tone_mode = mode
        self._tone_ids = list(variants_for(mode))
        self._tone_updating = True
        self.tone_row.set_model(Gtk.StringList.new([i18n.t(f"prefs.tone_{mode}_{v}") for v in self._tone_ids]))
        saved = self.cfg.get(f"{mode}_variant", self._tone_ids[0])
        self.tone_row.set_selected(self._tone_ids.index(saved) if saved in self._tone_ids else 0)
        self._tone_updating = False

    def _on_tone_changed(self, row: Adw.ComboRow, _param):
        idx = row.get_selected()
        if self._tone_updating or not 0 <= idx < len(self._tone_ids):
            return
        variant = self._tone_ids[idx]
        self.cfg[f"{self._tone_mode}_variant"] = variant
        set_theme_variant(self._tone_mode, variant)
        save_config(self.cfg)

    def _on_close_request(self, *_args) -> bool:
        if self._backdrop_save_id:
            GLib.source_remove(self._backdrop_save_id)
            self._backdrop_save_id = 0
            save_config(self.cfg)
        i18n.remove_language_listener(self._on_language_changed)
        Adw.StyleManager.get_default().disconnect(self._dark_handler)
        return False

    def _update_theme_model(self):
        theme_names = [
            i18n.t("prefs.theme_system"),
            i18n.t("prefs.theme_light"),
            i18n.t("prefs.theme_dark"),
        ]
        self.theme_row.set_model(Gtk.StringList.new(theme_names))

    def _on_language_changed(self, _lang: str):
        self.group_backdrop.set_title(i18n.t("prefs.backdrop_group"))
        self.backdrop_row.set_title(i18n.t("prefs.backdrop_enabled"))
        self.backdrop_row.set_subtitle(i18n.t("prefs.backdrop_desc"))
        self.backdrop_intensity_row.set_title(i18n.t("prefs.backdrop_intensity"))
        self.backdrop_intensity_row.set_subtitle(i18n.t("prefs.backdrop_intensity_desc"))
        self.set_title(i18n.t("prefs.title"))
        self.page_general.set_title(i18n.t("prefs.general"))
        self.page_appearance.set_title(i18n.t("prefs.appearance_page"))
        self.group_lang.set_title(i18n.t("prefs.language"))
        self.lang_row.set_title(i18n.t("prefs.language"))
        self.lang_row.set_subtitle(i18n.t("prefs.language_desc"))

        self.group_behavior.set_title(i18n.t("prefs.behavior_group"))
        self.group_streaming.set_title(i18n.t("prefs.streaming_group"))
        if hasattr(self, "btn_streaming_guide"):
            self.btn_streaming_guide.set_label(i18n.t("service.setup_guide_short"))
            self.btn_streaming_guide.set_tooltip_text(i18n.t("service.setup_guide_row_sub"))
        self.qobuz_row.set_subtitle(i18n.t("prefs.qobuz_desc"))
        self.tidal_row.set_subtitle(i18n.t("prefs.tidal_desc" if TIDAL_AVAILABLE else "prefs.tidal_coming_soon"))
        if hasattr(self, "spotify_row"):
            self.spotify_row.set_subtitle(i18n.t("prefs.spotify_desc"))
        if hasattr(self, "roon_row"):
            self.roon_row.set_subtitle(i18n.t("prefs.roon_desc"))
        self.close_tray_row.set_title(i18n.t("prefs.close_to_tray"))
        self.close_tray_row.set_subtitle(i18n.t("prefs.close_to_tray_desc"))

        self.group_ui.set_title(i18n.t("prefs.ui_group"))
        self.theme_row.set_title(i18n.t("prefs.theme"))
        self.tone_row.set_title(i18n.t("prefs.tone"))
        self.scale_row.set_title(i18n.t("prefs.scale"))
        self.scale_row.set_subtitle(i18n.t("prefs.scale_desc"))
        self.oscilloscope_row.set_title(i18n.t("prefs.oscilloscope_enabled"))
        self.oscilloscope_row.set_subtitle(i18n.t("prefs.oscilloscope_desc"))

        self.page_library.set_title(i18n.t("prefs.library_page"))
        self.group_folders.set_title(i18n.t("prefs.library_folders_group"))
        self.group_folders.set_description(i18n.t("prefs.library_folders_desc"))
        self.group_maintenance.set_title(i18n.t("prefs.maintenance_group"))
        self.row_scan.set_title(i18n.t("prefs.scan_new"))
        self.row_scan.set_subtitle(i18n.t("prefs.scan_new_desc"))
        self.row_reset.set_title(i18n.t("prefs.reset_db"))
        self.row_reset.set_subtitle(i18n.t("prefs.reset_db_desc"))

        self._rebuild_folder_rows()
        sel = self.theme_row.get_selected()
        self._update_theme_model()
        self.theme_row.set_selected(sel)
        self._refresh_tone_row(force=True)

    def _on_lang_changed(self, row: Adw.ComboRow, _param):
        idx = row.get_selected()
        if 0 <= idx < len(LANG_CODES):
            lang_code = LANG_CODES[idx]
            self.cfg["language"] = lang_code
            save_config(self.cfg)
            i18n.set_language(lang_code)
            if self.on_config_changed:
                self.on_config_changed(self.cfg)

    def _on_service_changed(self, row: Adw.SwitchRow, _param, key: str):
        self.cfg[key] = row.get_active()
        save_config(self.cfg)
        if self.on_config_changed:
            self.on_config_changed(self.cfg)

    def _on_close_to_tray_changed(self, row: Adw.SwitchRow, _param):
        active = row.get_active()
        self.cfg["close_to_tray"] = active
        save_config(self.cfg)
        if self.on_config_changed:
            self.on_config_changed(self.cfg)

    def _on_theme_changed(self, row: Adw.ComboRow, _param):
        idx = row.get_selected()
        theme = "system" if idx == 0 else ("light" if idx == 1 else "dark")
        self.cfg["theme"] = theme
        apply_theme(theme)
        self._refresh_tone_row()
        save_config(self.cfg)
        if self.on_config_changed:
            self.on_config_changed(self.cfg)

    def _on_backdrop_enabled_changed(self, row: Adw.SwitchRow, _param):
        enabled = row.get_active()
        self.cfg["backdrop_enabled"] = enabled
        self.backdrop_intensity_row.set_sensitive(enabled)
        save_config(self.cfg)
        if self.on_config_changed:
            self.on_config_changed(self.cfg)

    def _on_backdrop_intensity_changed(self, scale: Gtk.Scale):
        value = int(round(scale.get_value()))
        if value == self.cfg.get("backdrop_intensity"):
            return
        self.cfg["backdrop_intensity"] = value
        # Se aplica al instante mientras se arrastra; se guarda al terminar para no escribir en cada paso
        if self.on_config_changed:
            self.on_config_changed(self.cfg)
        if self._backdrop_save_id:
            GLib.source_remove(self._backdrop_save_id)
        self._backdrop_save_id = GLib.timeout_add(400, self._save_backdrop_intensity)

    def _save_backdrop_intensity(self) -> bool:
        self._backdrop_save_id = 0
        save_config(self.cfg)
        return False

    def _on_ui_scale_changed(self, row: Adw.SpinRow, _param):
        val = int(row.get_value())
        self.cfg["ui_scale"] = val
        apply_ui_scale(val)
        save_config(self.cfg)
        if self.on_config_changed:
            self.on_config_changed(self.cfg)

    def _on_oscilloscope_changed(self, row: Adw.SwitchRow, _param):
        active = row.get_active()
        self.cfg["oscilloscope_enabled"] = active
        save_config(self.cfg)
        if self.on_config_changed:
            self.on_config_changed(self.cfg)
