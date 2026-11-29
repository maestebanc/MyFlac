# MyFlac

[![Ko-fi](https://img.shields.io/badge/Ko--fi-¡Dame_argo!-ff5e5b?logo=kofi&logoColor=white)](https://ko-fi.com/marianitu)
[![Built with Antigravity AI](https://img.shields.io/badge/Generated_with_AI-Antigravity-8A2BE2)](https://github.com/maestebanc/MyFlac)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

**A clean, bit-perfect Hi-Res music player and library browser for the Linux desktop.**

MyFlac is designed for those who want to listen to their music collection in pristine audiophile quality, with zero unnecessary bloat, a modern GNOME/Libadwaita interface, and rich contextual information about every song, album, and artist.

> **AI-Generated Software Disclosure:** All code in MyFlac has been generated with AI using **Antigravity** (Google DeepMind), based on the product idea, functional design, testing, and direction of Miguel Angel Esteban.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/main-window-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="screenshots/main-window-light.png">
  <img src="screenshots/main-window-dark.png" alt="MyFlac main window">
</picture>

## Why MyFlac

No audio player on Linux quite matched what I was looking for: I wanted true bit-perfect hardware output without fighting system sound servers, automatic synchronized lyrics that scroll smoothly like in Roon or Apple Music, and a clean, native interface that looks at home on GNOME. Just like what drove me to conceive [MyTag](https://maestebanc.github.io/MyTag/), I designed MyFlac to fit my exact tastes and needs as a music lover, using **Antigravity** to generate its codebase.

### The MyFlac & MyTag Suite

MyFlac and [MyTag](https://maestebanc.github.io/MyTag/) are designed as companion applications:
- **[MyTag](https://maestebanc.github.io/MyTag/)**: Edit tags, batch-organize tracks, fetch high-resolution covers, and verify file integrity.
- **MyFlac**: Play your music in studio-grade fidelity, with hardware ALSA bit-perfect output, synchronized lyrics, and rich encyclopedia insights.

---

## Key Features

- **Official Qobuz Hi-Res Streaming**: Browse and stream millions of studio master FLAC albums up to 24-bit / 192 kHz directly inside MyFlac. Genre filters, editorial releases, and personal favorites with seamless one-click web login.
- **Native Spotify Integration**: Explore new releases, featured playlists, your personal playlists, full paginated artist discographies (albums, singles/EPs, compilations), and saved favorites with one-click OAuth 2.0 PKCE browser login. Automatically suspends Bit-Perfect exclusive mode and UPnP / DLNA remote outputs while listening to Spotify (320 kbps), seamlessly restoring your exclusive DAC or network streamer when returning to your local library or Qobuz Hi-Res.
- **UPnP / DLNA Network Streaming**: Cast your local music library and lossless streaming playback to any UPnP / DLNA compliant network receiver, streamer, or amplifier in bit-perfect lossless quality with live transport control and real-time metadata.
- **Pure Bit-Perfect Playback**: Direct hardware access to your DAC via exclusive ALSA (`hw:CARD=...,DEV=...`), negotiated with PipeWire/WirePlumber through the standard `org.freedesktop.ReserveDevice1` D-Bus protocol. No mixer, no digital volume (fixed at 0 dB), no dithering.
  - **Per-device**: enable *Bit-Perfect exclusive mode* for each DAC from the output selector; other outputs keep using the system mixer.
  - **Honest status**: the output selector shows what really reaches the DAC — `Bit-perfect · 192 kHz` when samples arrive untouched, *Resampled to 96 kHz* when the track exceeds the DAC's maximum rate, or *Reduced to 16 bits* if the DAC cannot take the track's bit depth.
  - **Hardware volume**: if the DAC has its own volume control (most USB DACs do), the volume slider drives it directly — attenuation happens in the DAC and the digital stream stays bit-perfect. The previous level is restored when the DAC is handed back to the system.
  - **Native DSD**: DSF files are sent to DSD-capable DACs as native DSD (`DSD_U32_BE`), without converting to PCM or packing into DoP. DACs without native DSD get a PCM conversion, clearly flagged as *DSD → PCM*.
  - **Plays nicely with the desktop**: the DAC is only held while music plays. After 10 seconds paused or stopped it is handed back to PipeWire, so other applications can use it; resuming reserves it again without freezing the interface.
- **Roon-Style Synchronized Lyrics**: Real-time line-by-line lyrics fetched via LRCLIB. Active lines are highlighted and kept centered with smooth scrolling; click any line to seek instantly to that position.
- **Ambient Backdrop & Artist Wallpapers**: The library background softly blurs and tints the artist's photography, preserving crisp readability while creating a modern, warm atmosphere.
- **Wikipedia & Discogs Insights**: Built-in tabs in the inspector panel displaying the story of the track, album, and artist — including release year, label, country, formats, musicians, producers, and liner notes, auto-translated to Spanish or Catalan.
- **Three Viewing Modes**:
  - **Main Window**: Dual-column browser (Artists and Albums), fast search, clean Libadwaita transport controls, and metadata inspector.
  - **Mini-Player (500×500 px)**: Compact floating square with clean album art or real-time oscilloscope, with auto-hiding HUD controls.
  - **Fullscreen Super-Player**: Immersive listening experience with high-resolution artist photography, translucent lyrics card, and phosphor oscilloscope.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/super-player-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="screenshots/super-player-light.png">
  <img src="screenshots/super-player-dark.png" alt="MyFlac Fullscreen Super-Player">
</picture>

- **System Tray Integration**: Standard StatusNotifierItem / AppIndicator. Left-click opens a sleek popup with cover art and progress bar; right-click opens a full D-Bus menu, and scrolling the mouse wheel adjusts the volume.
- **Ultra HD Cover Art**: If an embedded cover is low resolution (e.g. 500 px), MyFlac searches iTunes/Deezer for a matching high-resolution version (up to 2000 px) using strict pixel-correlation checks to ensure exact image identity. Press `Ctrl+P` to zoom into full-screen album art.
- **Multi-Format Audio Engine**: Seamless gapless playback for FLAC, MP3, WAV, AIFF, M4A/AAC, OGG Vorbis, OPUS, and DSD (DSF/DFF).
- **Trilingual Interface**: Full native support for **Spanish, Catalan, and English**, matching your desktop locale.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="screenshots/mini-player-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="screenshots/mini-player-light.png">
    <img src="screenshots/mini-player-dark.png" alt="MyFlac Mini-Player" width="400">
  </picture>
</p>

---

## Installation

Grab the pre-built packages from the [GitHub Releases page](https://github.com/maestebanc/MyFlac/releases).

### Flatpak (any Linux distribution) — recommended

Install from the official MyFlac repository and get automatic updates through GNOME Software or Discover:

```bash
flatpak install --from https://maestebanc.github.io/MyFlac/myflac.flatpakref
```

Or click **Install MyFlac** on the [official website](https://maestebanc.github.io/MyFlac/). The standalone `myflac-0.3.0.flatpak` bundle from the releases page also receives updates from the repository.

### Fedora / RHEL (RPM)

```bash
sudo dnf install ./myflac-0.3.0-1.noarch.rpm
```

### Debian / Ubuntu (24.04 LTS+, Debian 13+)

```bash
sudo apt install ./myflac_0.3.0-1_all.deb
```

### Arch Linux

Install the pre-built package with `pacman`:

```bash
sudo pacman -U myflac-0.3.0-1-any.pkg.tar.zst
```

Or build from source using the included `PKGBUILD`:

```bash
cd packaging/arch
makepkg -si
```

---

## Running from Source

MyFlac requires Python 3.11+, GTK4, Libadwaita, GStreamer, and PyGObject:

### System Dependencies

**Fedora**:
```bash
sudo dnf install python3 python3-gobject gtk4 libadwaita gstreamer1 gstreamer1-plugins-base gstreamer1-plugins-good
```

**Debian / Ubuntu**:
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gstreamer1.0-plugins-base gstreamer1.0-plugins-good
```

**Arch Linux**:
```bash
sudo pacman -S python python-gobject gtk4 libadwaita gst-plugins-base gst-plugins-good
```

### Clone and Run

```bash
git clone https://github.com/maestebanc/MyFlac.git
cd MyFlac
./run.sh
```

---

## Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| <kbd>Space</kbd> | Play / Pause |
| <kbd>Ctrl</kbd> + <kbd>→</kbd> / <kbd>←</kbd> | Next / Previous track |
| <kbd>Shift</kbd> + <kbd>→</kbd> / <kbd>←</kbd> | Seek ±10 seconds |
| <kbd>Ctrl</kbd> + <kbd>↑</kbd> / <kbd>↓</kbd> | Volume up / down |
| <kbd>Ctrl</kbd> + <kbd>1</kbd> | Main Window view |
| <kbd>Ctrl</kbd> + <kbd>2</kbd> | Mini-Player view (500×500) |
| <kbd>Ctrl</kbd> + <kbd>3</kbd> / <kbd>F11</kbd> | Fullscreen Super-Player |
| <kbd>Ctrl</kbd> + <kbd>P</kbd> | Full-size Cover Popup |
| <kbd>Ctrl</kbd> + <kbd>I</kbd> | Toggle Cover / Artist Photo mode |
| <kbd>Ctrl</kbd> + <kbd>E</kbd> | Toggle Bit-Perfect Exclusive mode |
| <kbd>Ctrl</kbd> + <kbd>,</kbd> | Open Preferences |
| <kbd>Ctrl</kbd> + <kbd>?</kbd> / <kbd>F1</kbd> | Keyboard Shortcuts cheat-sheet |
| <kbd>Ctrl</kbd> + <kbd>Q</kbd> | Quit MyFlac |

---

## Support / Donaciones

Si te gusta MyFlac y quieres apoyar su desarrollo o invitar a un café:

[![Ko-fi](https://img.shields.io/badge/Ko--fi-¡Dame_argo!-ff5e5b?logo=kofi&logoColor=white)](https://ko-fi.com/marianitu)

---

## License

MyFlac is open-source software released under the [GNU General Public License v3.0 or later (GPL-3.0-or-later)](LICENSE).
