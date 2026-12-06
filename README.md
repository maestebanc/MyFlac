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

- **Roon Server & Bit-Perfect Roon Bridge Integration**: Turn any Linux desktop into both a native GNOME Roon controller and a lossless **Roon Bridge** audio endpoint (SlimProto TCP `3483`, up to 24-bit / 192 kHz FLAC & PCM routed straight into MyFlac's Bit-Perfect ALSA engine or UPnP output). Includes automatic SOOD LAN discovery, unified global search across your local Roon library and linked Qobuz/TIDAL accounts, playlists, and Live Radio.
- **Official Qobuz Hi-Res Streaming**: Browse and stream millions of studio master FLAC albums up to 24-bit / 192 kHz directly inside MyFlac. Genre filters, editorial releases, and personal favorites with seamless one-click web login.
- **Native Spotify Integration**: Explore new releases, featured playlists, your personal playlists, full paginated artist discographies (albums, singles/EPs, compilations), and saved favorites with one-click OAuth 2.0 PKCE browser login. Automatically suspends Bit-Perfect exclusive mode and UPnP / DLNA remote outputs while listening to Spotify (320 kbps), seamlessly restoring your exclusive DAC or network streamer when returning to your local library, Roon, or Qobuz Hi-Res.
- **UPnP / DLNA Network Streaming**: Cast your local music library and lossless streaming playback to any UPnP / DLNA compliant network receiver, streamer, or amplifier in bit-perfect lossless quality with live transport control and real-time metadata.
- **Original-Year Discography Sorting, Live Links & Full Session Restore**: Sort artist discographies ascending or descending by **Original Release Year** (ignoring remaster/reissue dates), Relevance, or Title, with sticky artist and album headers while scrolling. Click any **Artist** or **Album** name in the bottom transport bar, album header, or right-hand inspector panel to jump straight to that artist's discography or album tracklist on the active service with live orange playing indicators — and reopen MyFlac right where you left off (same service, open album, and active track ready to resume).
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

Or click **Install MyFlac** on the [official website](https://maestebanc.github.io/MyFlac/). The standalone `myflac-0.4.0.flatpak` bundle from the releases page also receives updates from the repository.

### Fedora / RHEL (RPM)

```bash
sudo dnf install ./myflac-0.4.0-1.noarch.rpm
```

### Debian / Ubuntu (24.04 LTS+, Debian 13+)

```bash
sudo apt install ./myflac_0.4.0-1_all.deb
```

### Arch Linux

Install the pre-built package with `pacman`:

```bash
sudo pacman -U myflac-0.4.0-1-any.pkg.tar.zst
```

Or build from source using the included `PKGBUILD`:

```bash
cd packaging/arch
makepkg -si
```

---

## Service & Audio Configuration Guide

You can show or hide individual streaming tabs at any time from **Preferences (`Ctrl+,`) → General → Streaming Services**.

### 1. Local & Network Music Libraries (SMB / NFS)
1. Open **Preferences (`Ctrl+,`) → Library** (or use the first-run welcome assistant).
2. Add one or more local folders or mounted NAS shares (SMB/CIFS or NFS). Cover art, LRC lyrics, and session restore run asynchronously in the background so network shares never freeze the interface.
3. Click **Scan for new tracks** anytime you add albums, or **Reset database** for a full clean re-index.

### 2. Bit-Perfect Exclusive Mode & Native DSD
1. Click the **Audio Output** button (speaker icon in the transport bar) and select your USB or PCI DAC (not *System default*).
2. Toggle **Bit-Perfect exclusive mode** on for that DAC (or press `Ctrl+E`).
3. MyFlac negotiates exclusive hardware access (`hw:CARD=...,DEV=...`) with PipeWire/WirePlumber via `org.freedesktop.ReserveDevice1`:
   - Sample rate and bit depth switch automatically to match each track (`44.1`–`384 kHz`, `16`/`24`/`32-bit`, or native `DSD_U32_BE` on DSD-capable DACs).
   - If your DAC exposes a hardware mixer, MyFlac's volume slider controls the DAC's internal attenuator while keeping the digital PCM/DSD stream untouched at `0 dB`.
   - Pausing or stopping playback for 10 seconds automatically hands the DAC back to PipeWire so desktop audio keeps working seamlessly.

### 3. Roon Server & Bit-Perfect Roon Bridge
MyFlac acts simultaneously as a **Roon Core controller** (browsing, unified search across local files + linked Qobuz/TIDAL, playlists, and Live Radio) and a **Bit-Perfect Roon Bridge audio endpoint** (receiving lossless FLAC/PCM up to 24-bit / 192 kHz directly into MyFlac's audio engine):

1. **Connect to Roon Core**: Open the **Roon** tab in MyFlac and click **Configure Roon**. MyFlac automatically discovers Roon Servers on your LAN via SOOD (`UDP 9003`), or you can enter your Roon Server's IP and port (`9330` by default) manually and click **Connect**.
2. **Authorize the Extension in Roon**: Open the official Roon app on any device, go to **Settings → Extensions**, and click **Enable** next to **MyFlac Hi-Res Player**.
3. **Enable the «MyFlac» Audio Zone in Roon**:
   - In Roon, go to **Settings → Setup** and make sure **Enable Squeezebox Support** is turned **On** (MyFlac uses Roon's lossless SlimProto `TCP 3483` streaming transport, which requires zero external daemons or proprietary binaries).
   - Go to **Settings → Audio**, find **MyFlac** under the *Squeezebox* section, click **Enable**, and name it `MyFlac`.
   - Once enabled, pressing Play on any album, track, or radio station in MyFlac's **Roon** tab streams bit-perfect audio directly through MyFlac's configured DAC (including ALSA Bit-Perfect exclusive mode), oscilloscope, synced lyrics, and Wikipedia/Discogs inspector!

### 4. Qobuz Hi-Res
1. Open the **Qobuz** tab and click **Sign in**. Built-in client credentials work out of the box with zero manual API setup.
2. Sign in with your Qobuz email/password or via the embedded web login (on native RPM/DEB/Arch packages, install `webkitgtk-6.0` / `gir1.2-webkit-6.0` if you sign in through Google or Apple SSO; Flatpak includes everything).
3. Streams studio master FLAC up to **24-bit / 192 kHz** compatible with Bit-Perfect exclusive mode and UPnP / DLNA casting.

### 5. Spotify
1. Requires an active **Spotify Premium** subscription.
2. Open the **Spotify** tab and click **Sign in with Spotify** — your default browser opens a secure OAuth 2.0 PKCE authorization page and returns automatically to MyFlac.
3. Flatpak includes all dependencies out of the box; on native RPM/DEB/Arch packages, make sure `yt-dlp` is installed.
4. While browsing or playing Spotify (`320 kbps`), MyFlac automatically suspends Bit-Perfect exclusive mode and remote UPnP outputs (routing cleanly through PipeWire), and **automatically restores** your exclusive DAC or UPnP streamer as soon as you switch back to Local Library, Roon, or Qobuz.

### 6. UPnP / DLNA Network Streamers
1. Connect your Linux PC and your UPnP / DLNA streamer, AV receiver, or network amplifier to the same local network.
2. Click the **Audio Output** button in MyFlac: discovered UPnP / DLNA renderers appear automatically under **Network Outputs**.
3. Select your streamer to send untouched local files and lossless Qobuz streams over HTTP.
   - *Firewall tip*: Because UPnP renderers pull the audio stream back from MyFlac's local HTTP media gateway, ensure your Linux firewall (`firewalld` or `ufw`) allows incoming TCP connections from your LAN subnet if playback stays at `0:00`.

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
