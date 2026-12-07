%define srcdir %{getenv:MYFLAC_SRCDIR}
# El código va en /usr/share/myflac y el lanzador lo añade a sys.path: el paquete sirve para cualquier
# versión de Python 3 (en site-packages quedaba atado a la versión de Python de la máquina que lo construye)
%define appdir /usr/share/myflac

Name:           myflac
Version:        0.4.0
Release:        1%{?dist}
Summary:        Bit-perfect Hi-Res audio player for GNOME
License:        GPL-3.0-or-later
URL:            https://maestebanc.github.io/MyFlac/
BuildArch:      noarch

Requires:       python3 >= 3.11
Requires:       python3-mutagen
Requires:       python3-pillow
Requires:       python3-gobject
Requires:       gtk4 >= 4.10
Requires:       libadwaita >= 1.4
Requires:       gstreamer1
Requires:       gstreamer1-plugins-base
Requires:       gstreamer1-plugins-good
Recommends:     gstreamer1-plugin-libav
Recommends:     webkitgtk6.0
Recommends:     yt-dlp

%description
MyFlac is an audiophile, bit-perfect music player built specifically for GNOME
and Linux. Features hardware ALSA direct mode, Roon Server & Bit-Perfect Roon
Bridge integration, official Qobuz Hi-Res and native Spotify streaming,
UPnP / DLNA lossless network casting, column browser, synchronized lyrics with
live scroll, rich album/artist metadata from Wikipedia and Discogs, system tray
mini-player and fullscreen Super-Player.

%install
rm -rf %{buildroot}
mkdir -p %{buildroot}%{appdir}
cp -r %{srcdir}/myflac %{buildroot}%{appdir}/
find %{buildroot}%{appdir}/myflac -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

mkdir -p %{buildroot}/usr/bin
cat > %{buildroot}/usr/bin/myflac <<'LAUNCHER'
#!/usr/bin/python3
import sys
# MyFlac se instala en /usr/share/myflac, fuera de site-packages: así no depende de la versión de Python
sys.path.insert(0, "/usr/share/myflac")
from myflac.app import main
if __name__ == "__main__":
    sys.exit(main())
LAUNCHER
chmod 755 %{buildroot}/usr/bin/myflac

mkdir -p %{buildroot}/usr/share/applications
cp %{srcdir}/data/com.maestebanc.MyFlac.desktop %{buildroot}/usr/share/applications/

mkdir -p %{buildroot}/usr/share/metainfo
cp %{srcdir}/data/com.maestebanc.MyFlac.metainfo.xml %{buildroot}/usr/share/metainfo/

for size in 16 22 24 32 48 64 128 256 512; do
  mkdir -p %{buildroot}/usr/share/icons/hicolor/${size}x${size}/apps
  cp %{srcdir}/myflac/resources/icons/hicolor/${size}x${size}/apps/com.maestebanc.MyFlac.png %{buildroot}/usr/share/icons/hicolor/${size}x${size}/apps/
done
mkdir -p %{buildroot}/usr/share/icons/hicolor/scalable/apps
cp %{srcdir}/myflac/resources/icons/hicolor/scalable/apps/com.maestebanc.MyFlac.svg %{buildroot}/usr/share/icons/hicolor/scalable/apps/
mkdir -p %{buildroot}/usr/share/icons/hicolor/symbolic/apps
cp %{srcdir}/myflac/resources/icons/hicolor/symbolic/apps/*.svg %{buildroot}/usr/share/icons/hicolor/symbolic/apps/
mkdir -p %{buildroot}/usr/share/icons/hicolor/symbolic/actions
cp %{srcdir}/myflac/resources/icons/hicolor/symbolic/actions/*.svg %{buildroot}/usr/share/icons/hicolor/symbolic/actions/

%files
%{appdir}/myflac
/usr/bin/myflac
/usr/share/applications/com.maestebanc.MyFlac.desktop
/usr/share/metainfo/com.maestebanc.MyFlac.metainfo.xml
/usr/share/icons/hicolor/*/apps/com.maestebanc.MyFlac.png
/usr/share/icons/hicolor/scalable/apps/com.maestebanc.MyFlac.svg
/usr/share/icons/hicolor/symbolic/apps/*.svg
/usr/share/icons/hicolor/symbolic/actions/*.svg

%post
update-desktop-database -q /usr/share/applications &>/dev/null || :
gtk-update-icon-cache -q /usr/share/icons/hicolor &>/dev/null || :

%changelog
* Mon Dec 07 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.4.0-1
- System volume sync with PipeWire / PulseAudio on the System Default output (slider, media keys and GNOME volume control stay in step).
- English interface when the system language is neither Spanish nor Catalan; fixed Spotify sign-in labels.
- Roon: double-clicking a track plays it followed by the rest of its album or list.
- Installed under /usr/share/myflac so the package works with any Python 3 version.
- Roon Server & Bit-Perfect Roon Bridge integration (SlimProto up to 24-bit/192 kHz FLAC/PCM, SOOD auto-discovery, unified global search across local library, Qobuz and TIDAL, playlists and Live Radio).
- Catalog and artist discography sorting by Original Release Year, Popularity, Title, or Artist (ascending/descending) with fixed sticky headers while scrolling.
- Clickable Artist and Album navigation across the transport bar, album header, and inspector panel with orange playing highlights and live wave indicators.
* Sun Nov 29 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.3.0-1
- Native Spotify streaming integration with OAuth PKCE browser login, playlists, and full artist discographies.
- Smart source-aware output management automatically suspending Bit-Perfect and UPnP / DLNA on Spotify.
- Redesigned flat Libadwaita playback transport controls.

* Tue Oct 27 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.2.7-1
- Built-in default client credentials for zero-configuration Qobuz Hi-Res streaming out of the box.

* Tue Oct 27 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.2.6-1
- Unified multi-distribution symbolic icon system and Flatpak icon theme paths.

* Tue Oct 27 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.2.5-1
- Native XDG user config and cache architecture for sandboxed Flatpak environments.

* Sun Oct 25 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.2.4-1
- Concurrent UPnP / DLNA media server with MPEG-DASH to FLAC streaming gateway and cross-view volume sync.

* Sat Oct 03 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.2.3-1
- Official Qobuz Hi-Res streaming integration and UPnP / DLNA lossless network playback.

* Fri Oct 02 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.2.1-1
- Oscilloscope relocated to bottom-left mini-cover in main window to keep main artwork clear.
- Compact oscilloscope bottom strip with gentle alpha fade in Mini Player and Super Player.
- Active lyrics line zoom, bold emphasis, text glow, and silky smooth organic scrolling.
- Bundled window-pop-out-symbolic icon for Ubuntu/Yaru compatibility.

* Tue Sep 29 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.2.0-1
- Safe exclusive mode negotiation with WirePlumber (the DAC no longer disappears from the system).
- Native DSD playback on DSD-capable DACs; DSD128+ converted to 352.8 kHz PCM in exclusive mode.
- DAC hardware volume in exclusive mode, restored when the DAC is handed back.
- Honest transport status in the output selector (bit-perfect, resampling, reduced bits, DSD).
- Network libraries: covers, lyrics and session restore no longer freeze the interface.
- Redesigned output selector and tabbed preferences without scrolling.
- Light and dark theme tones (Warm Paper and Obsidian by default).

* Tue Sep 29 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.1.2-1
- Header bar theme toggle button (dark / Soft Slate light mode).
- Super Player expanded to 80% screen height with 4 tabs (Lyrics, Track, Album, Artist).
- Limited log file size to 2 MB with automatic rotation.

* Sun Sep 27 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.1.1-1
- Added close behavior setting: quit completely or keep running in system tray.

* Sun Sep 27 2026 Miguel Angel Esteban <maestebanc@gmail.com> - 0.1.0-1
- Initial public release of MyFlac.
- Hardware ALSA bit-perfect output with D-Bus device reservation.
- Dual-column library browser with search and metadata scanner.
- Synchronized LRC lyrics display with interactive seek.
- Artist wallpaper & ambient backdrop blur behind library.
- Ultra HD album art fetching with pixel-correlation validation.
- Rich artist and album metadata cards from Wikipedia & Discogs with automatic translation.
- System tray integration with mini-player popup and volume control.
- Floating 500x500 mini-player with Apple Music-inspired HUD.
- Fullscreen Super-Player with oscilloscope.
