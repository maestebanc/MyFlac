/**
 * MyFlac — Official Landing Page Script (v0.4.0)
 * Multi-language engine (ES, EN, CA, FR, DE, NL), theme handling, interactive gallery, tabs, lightbox, and clipboard copy.
 */

// ==========================================
// 1. Translations Dictionary (ES, EN, CA, FR, DE, NL)
// ==========================================
const translations = {
  es: {
    fmt_roon: "(receptor FLAC/PCM hasta 24/192)",
    fmt_flac: "(hasta 24-bit / 384 kHz)",
    fmt_wav: "(PCM sin compresión)",
    fmt_dsd: "(DSF / DFF — nativo en DAC compatibles)",
    fmt_qobuz: "(FLAC streaming hasta 24/192)",
    fmt_spotify: "(requiere cuenta Premium · 320 kbps)",
    fmt_upnp: "(receptores y streamers de red)",
    dl_recommended: "Recomendado",
    dl_any_distro: "Cualquier distribución Linux",
    dl_rpm_type: "Paquete RPM nativo",
    dl_rpm_desc: "Integración completa con el sistema para Fedora 40/41/42+ y distribuciones RPM.",
    dl_deb_desc: "Paquete deb estándar con resolución de dependencias mediante apt.",
    dl_arch_desc: "Paquete binario optimizado con compresión zstandard para pacman.",
    dl_rpm_btn: "Descargar .rpm (905 KB)",
    dl_deb_btn: "Descargar .deb (333 KB)",
    dl_arch_btn: "Descargar .pkg.tar.zst (408 KB)",
    footer_tagline: "— Idea, diseño y dirección de Miguel Ángel Esteban",
    footer_ai_note: "Código generado íntegramente con IA mediante Antigravity (Google DeepMind).",
    footer_kofi: "☕ ¡Dame argo! (Ko-fi)",
    meta_description: "MyFlac es un reproductor de música audiófilo y gratuito para Linux y GNOME: sonido bit-perfect, integración con Roon Server y Roon Bridge, streaming de Qobuz Hi-Res y Spotify, emisión UPnP / DLNA, DSD nativo y letras sincronizadas.",
    btn_install: "Instalar MyFlac v0.4.0",
    btn_install_sub: "Flatpak · actualizaciones automáticas",
    btn_other_packages: "RPM · DEB · Arch Linux",
    install_hint: "Se abre en GNOME Software o Discover. También desde la terminal:",
    copy_btn: "Copiar",
    dl_flatpak_desc: "Instalación aislada y segura, con actualizaciones automáticas desde GNOME Software o Discover.",
    dl_flatpak_install: "Instalar con actualizaciones automáticas",
    dl_flatpak_bundle: "o descarga el paquete .flatpak (12.0 MB)",
    page_title: "MyFlac — Reproductor de música Hi-Res y Bit-Perfect para Linux",
    meta_desc: "Reproductor audiófilo nativo GTK4/Libadwaita con sonido bit-perfect, Roon Server y Roon Bridge integrado, streaming de Qobuz Hi-Res y Spotify, emisión UPnP / DLNA, DSD nativo y letras sincronizadas.",

    // Header
    nav_signal: "Ruta de Señal",
    nav_about: "Por qué MyFlac",
    nav_features: "Características",
    nav_screenshots: "Capturas",
    nav_formats: "Formatos",
    nav_download: "Descargar",
    nav_faq: "Guía y FAQ",
    nav_kofi: "¡Dame argo!",

    // Hero
    hero_badge: "Versión 0.4.0 • Roon Server & Bridge, Qobuz Hi-Res, Spotify y UPnP / DLNA",
    hero_title: "Tu música local y tus plataformas de streaming con máxima fidelidad",
    hero_subtitle: "Un reproductor audiófilo moderno para Linux y GNOME. Sonido bit-perfect directo a tu DAC, integración con Roon Server y receptor Roon Bridge sin pérdidas, Qobuz Hi-Res y Spotify integrados, emisión UPnP / DLNA, letras sincronizadas y fichas de Wikipedia y Discogs.",
    telemetry_upnp: "Streamers de Red",
    btn_download: "Descargar para Linux",
    btn_github: "Código en GitHub",
    zoom_hint: "Haz clic en la captura para ampliar en alta resolución",

    // Signal Path
    signal_eyebrow: "Arquitectura de Audio",
    signal_title: "Ruta de señal transparente e inteligente según cada fuente",
    signal_subtitle: "Cada muestra sin pérdidas viaja intacta hasta tu DAC o tu streamer UPnP / DLNA, y al usar fuentes con compresión como Spotify el motor adapta la salida automáticamente y restaura tu DAC exclusivo al volver.",
    sig_node1_title: "Colección Local, Roon, Qobuz Hi-Res y Spotify",
    sig_node1_desc: "Archivos locales o en red (SMB / NFS) en FLAC, WAV, AIFF, ALAC y DSD, servidor Roon Core con puente Roon Bridge sin pérdidas, catálogo oficial de Qobuz Studio Master hasta 24/192 y exploración nativa de Spotify.",
    sig_node2_title: "Motor Bit-Perfect y Gestión por Fuente",
    sig_node2_desc: "Negociación limpia con PipeWire / WirePlumber por D-Bus. Sin remuestreo ni dither en fuentes sin pérdidas, y conmutación automática inteligente al alternar con Spotify.",
    sig_node3_title: "DAC por ALSA Exclusivo o UPnP / DLNA",
    sig_node3_desc: "Salida directa por hardware al DAC con control de volumen analógico/hardware integrado, o envío sin pérdidas por red a cualquier streamer, receptor o amplificador UPnP / DLNA.",

    // Why MyFlac
    about_eyebrow: "Ingeniería y Diseño",
    about_title: "Por qué MyFlac",
    about_subtitle: "Diseñado pensando en quien ama escuchar música con calma, apreciar cada instrumento y disfrutar de una experiencia visual a la altura de su equipo.",

    card_tag_roon: "Nuevo · v0.4.0",
    card_tag_new: "Destacado · Qobuz Studio Hi-Res",
    card_tag_spotify: "Spotify Premium",
    card_tag_upnp: "Audio en Red",

    feat_roon_title: "Roon Server y Receptor Bit-Perfect Roon Bridge",
    feat_roon_desc: "Convierte tu equipo Linux en mando nativo de Roon Core y receptor de audio sin pérdidas Roon Bridge a la vez, sin demonios externos. Autodescubrimiento SOOD en red local, flujo FLAC y PCM hasta 24-bit / 192 kHz directo a tu DAC exclusivo ALSA, búsqueda global unificada (biblioteca local y Qobuz / TIDAL en Roon), playlists y Live Radio.",

    feat_nav_title: "Año Original y Navegación Viva",
    feat_nav_desc: "Ordena las discografías de cualquier artista en sentido ascendente o descendente por su año real de publicación original (ignorando reediciones), relevancia o título con cabeceras fijas. Pulsa en cualquier artista o álbum para saltar a su ficha en vivo y retoma al abrir exactamente el último servicio, disco y canción.",

    feat_qobuz_title: "Streaming Oficial Qobuz Hi-Res",
    feat_qobuz_desc: "Accede al catálogo oficial de Qobuz en calidad FLAC hasta 24-bit / 192 kHz directamente desde MyFlac. Explora por géneros, novedades y lanzamientos destacados, gestiona tus álbumes, pistas y artistas favoritos, e inicia sesión con un clic para reproducir con salida Bit-Perfect.",

    feat_spotify_title: "Spotify Integrado Nativo",
    feat_spotify_desc: "Conecta tu cuenta Spotify Premium en un clic por OAuth y explora novedades, listas destacadas, tus playlists y discografías completas paginadas con letras sincronizadas y fichas enciclopédicas. Requiere suscripción de pago (Spotify Premium). Desactiva automáticamente Bit-Perfect y salidas remotas en Spotify y restaura tu DAC al volver.",

    feat_upnp_title: "Emisión en Red UPnP / DLNA",
    feat_upnp_desc: "Envía tu música local y tus reproducciones de streaming sin pérdidas a cualquier receptor, amplificador o streamer de red compatible con UPnP / DLNA en calidad Hi-Res, con control de transporte e información en tiempo real.",

    feat_bitperfect_title: "Sonido Puro Bit-Perfect y DSD Nativo",
    feat_bitperfect_desc: "Acceso directo por hardware a tu DAC mediante ALSA exclusivo, negociado con PipeWire sin que el sistema pierda el dispositivo. Sin remuestreo ni dither, DSD nativo en DAC compatibles y volumen controlado en el propio DAC. El selector te indica en todo momento qué llega realmente.",

    feat_lyrics_title: "Letras Sincronizadas estilo Roon",
    feat_lyrics_desc: "Descarga automática de letras sincronizadas (LRC) para tu música local, Roon, Qobuz y Spotify. El verso activo destaca con desplazamiento suave centrado en pantalla y puedes hacer clic en cualquier línea para saltar a ese segundo exacto.",

    feat_backdrop_title: "Diseño Libadwaita y Diez Tonos de Tema",
    feat_backdrop_desc: "Controles de transporte planos integrados nativamente con GNOME y diez tonos pensados para leer sin fatiga: Papel cálido y Obsidiana por defecto, más Pizarra, Grafito, Salvia, Medianoche, Espresso u OLED, con fondo opcional del artista.",

    feat_info_title: "Fichas de Wikipedia y Discogs",
    feat_info_desc: "Pestañas integradas para explorar la historia del tema, el disco y el artista: año, sello, créditos de músicos y productores, y notas de edición, traducidas automáticamente a tu idioma.",

    feat_views_title: "Tres Vistas para Cada Momento",
    feat_views_desc: "Navegador por columnas para explorar tu colección, Mini-Reproductor flotante de 500×500 px para trabajar sin distracciones, o el Super-Reproductor a pantalla completa con osciloscopio fósforo.",

    feat_tray_title: "Icono en la Bandeja del Sistema",
    feat_tray_desc: "Un clic izquierdo abre una elegante ventanita con portada y barra de progreso; el clic derecho ofrece un menú D-Bus completo, y la rueda del ratón ajusta el volumen al instante.",

    // Gallery
    gallery_title: "Galería de Capturas",
    gallery_subtitle: "Descubre las distintas interfaces y modos de visualización de MyFlac.",
    tab_main: "Ventana Principal",
    tab_super: "Super-Reproductor",
    tab_mini: "Mini-Reproductor",
    cap_main: "Ventana principal: navegador por columnas (Artistas / Álbumes), fondo ambiental desenfocado, barra de transporte y panel inspector con fichas y especificaciones audiófilas.",
    cap_super: "Super-Reproductor a pantalla completa: fondo dinámico con fotografía en alta resolución del artista, tarjeta translúcida de letras sincronizadas y controles flotantes.",
    cap_mini: "Mini-Reproductor flotante (500×500 px): portada limpia o con osciloscopio interactivo y controles HUD auto-ocultables que aparecen al pasar el ratón.",

    // Formats
    formats_eyebrow: "Estándares de Estudio",
    formats_title: "Soporte Multiformato",
    formats_subtitle: "Reproduce con total soltura los formatos de audio más populares, tus plataformas de streaming y los estándares Hi-Res más exigentes.",

    // Download
    dl_title: "Descarga e Instalación",
    dl_subtitle: "Elige el paquete adecuado para tu distribución GNU/Linux.",
    copied_text: "¡Copiado!",
    copy_text: "Copiar",

    // FAQ & Setup Guide
    faq_eyebrow: "Configuración y Ayuda",
    faq_title: "Guía de Servicios y Preguntas Frecuentes",
    faq_subtitle: "Cómo configurar paso a paso Roon, Qobuz Hi-Res, Spotify, tu DAC en modo Bit-Perfect y la emisión en red UPnP / DLNA.",
    faq_q1: "¿Cómo configuro Roon Server y el receptor Bit-Perfect Roon Bridge en MyFlac?",
    faq_a1_1: "1. Conecta con tu Roon Core: abre la pestaña Roon en MyFlac y pulsa Configurar Roon. MyFlac detectará automáticamente tu servidor en la red local (SOOD UDP 9003) o puedes escribir su IP y puerto (9330 por defecto).",
    faq_a1_2: "2. Autoriza la extensión: en la app oficial de Roon entra en Ajustes → Extensiones y pulsa Activar (Enable) junto a «MyFlac Hi-Res Player».",
    faq_a1_3: "3. Habilita la zona de audio «MyFlac»: en Roon ve a Ajustes → Configuración y activa «Permitir compatibilidad con Squeezebox». Después entra en Ajustes → Audio, busca «MyFlac» en el bloque Squeezebox y pulsa Activar. Desde ese momento MyFlac reproducirá tu biblioteca de Roon, tus cuentas vinculadas de Qobuz o TIDAL y Live Radio en FLAC/PCM hasta 24-bit / 192 kHz directamente por tu DAC Bit-Perfect, con osciloscopio, letras y fichas.",
    faq_q2: "¿Cómo inicio sesión y reproduzco en Qobuz Hi-Res?",
    faq_a2_1: "MyFlac incluye soporte directo para Qobuz sin necesidad de configurar claves ni credenciales de desarrollador manualmente. Solo tienes que abrir la pestaña Qobuz y pulsar Iniciar sesión con tu correo/contraseña o mediante la ventana web integrada.",
    faq_a2_2: "En Flatpak todo viene incluido de serie; si usas paquetes nativos (RPM, DEB o Arch) e inicias sesión mediante cuenta de Google o Apple, instala el paquete opcional webkitgtk-6.0 (gir1.2-webkit-6.0). La reproducción alcanza calidad Studio Master FLAC hasta 24-bit / 192 kHz y funciona tanto con salida exclusiva ALSA como con streamers UPnP / DLNA.",
    faq_q3: "¿Qué requisitos tiene Spotify integrado y qué ocurre con el modo Bit-Perfect?",
    faq_a3_1: "Requiere una suscripción activa a Spotify Premium. Abre la pestaña Spotify y pulsa Iniciar sesión: se abrirá tu navegador habitual para autorizar la cuenta de forma segura por OAuth 2.0 PKCE en un clic. En Flatpak viene todo incluido; en paquetes nativos asegúrate de tener instalado yt-dlp.",
    faq_a3_2: "Mientras usas Spotify (320 kbps), MyFlac suspende automáticamente el modo exclusivo Bit-Perfect y las salidas UPnP / DLNA para enrutar el audio por el mezclador del sistema sin tocar tus preferencias, y restaura tu DAC exclusivo o streamer de red en cuanto vuelves a tu biblioteca local, Roon o Qobuz.",
    faq_q4: "¿Cómo activo el modo exclusivo Bit-Perfect, el volumen hardware del DAC y el DSD nativo?",
    faq_a4_1: "Pulsa el icono del altavoz en la barra de reproducción, elige tu DAC USB o PCI (no la salida «Predeterminada del sistema») y activa el interruptor Modo exclusivo Bit-Perfect (o pulsa Ctrl+E). Puedes dejarlo activado por dispositivo.",
    faq_a4_2: "MyFlac negocia la reserva limpia del DAC con PipeWire / WirePlumber mediante ReserveDevice1: envía las muestras intactas a 0 dB cambiando automáticamente de frecuencia (44.1 a 384 kHz o DSD_U32_BE nativo), maneja el control de volumen interno del propio DAC si dispone de él y devuelve la tarjeta al escritorio tras 10 segundos en pausa.",
    faq_q5: "¿Cómo envío música a mi streamer o amplificador UPnP / DLNA en red?",
    faq_a5_1: "Conecta tu ordenador Linux y tu receptor, amplificador o streamer en la misma red local. Al abrir el selector de salida de audio en MyFlac aparecerán automáticamente los dispositivos UPnP / DLNA descubiertos: selecciónalo para enviar pistas locales y streaming de Qobuz sin pérdidas.",
    faq_a5_2: "Consejo de cortafuegos: en UPnP es el propio streamer quien descarga el flujo de audio desde el servidor HTTP temporal de MyFlac. Si ves que el receptor recibe la pista pero se queda en 0:00, permite las conexiones entrantes desde tu red local en tu firewall (firewalld o ufw).",
    faq_tag_lib: "Biblioteca",
    faq_q6: "¿Cómo añado carpetas locales o un NAS (SMB / NFS) y oculto los servicios que no utilizo?",
    faq_a6_1: "Abre Preferencias (Ctrl+,) → Biblioteca para añadir tantas carpetas locales o recursos compartidos montados por red (SMB / CIFS o NFS) como quieras. Las carátulas, letras y restauración de sesión se leen en segundo plano para que las unidades en red nunca congelen la interfaz.",
    faq_a6_2: "Si solo usas tu colección local o únicamente algunos servicios, ve a Preferencias → General → Servicios de Streaming y desactiva con un clic las pestañas de Qobuz, Roon o Spotify que no quieras ver en la barra superior.",
    faq_tag_ui: "Navegación",
    faq_q7: "¿Cómo funciona la ordenación por año original y los enlaces rápidos al artista o álbum?",
    faq_a7_1: "En la vista de discografía de cualquier artista dispones de selectores para ordenar en sentido ascendente o descendente por Año (priorizando siempre el año real en que se publicó originalmente el álbum y no el de su reedición o remaster), Relevancia o Título, manteniendo fija la cabecera al desplazarte.",
    faq_a7_2: "Además, puedes pulsar sobre el nombre del artista o del álbum en la barra inferior, en la cabecera del disco o en el panel derecho para ir directamente a todos sus discos o canciones con resaltado naranja en vivo, y al volver a abrir MyFlac se restaura automáticamente el último servicio, álbum y tema donde lo dejaste.",
    faq_q8: "¿Qué paquete es recomendable instalar: Flatpak o el paquete nativo de mi distribución?",
    faq_a8_1: "Recomendamos el paquete Flatpak oficial en cualquier distribución: incluye todas las dependencias listas para usar, tiene permisos configurados para acceder directamente a tu DAC ALSA (/dev/snd) y a tu carpeta de música, y recibe actualizaciones automáticas desde GNOME Software o Discover.",
    faq_a8_2: "Si prefieres integración directa con el gestor de paquetes del sistema, tienes paquetes nativos ligeros .rpm (Fedora / RHEL / openSUSE), .deb (Debian / Ubuntu) y .pkg.tar.zst (Arch / Manjaro / EndeavourOS) en cada lanzamiento."
  },

  en: {
    fmt_roon: "(FLAC/PCM endpoint up to 24/192)",
    fmt_flac: "(up to 24-bit / 384 kHz)",
    fmt_wav: "(uncompressed PCM)",
    fmt_dsd: "(DSF / DFF — native on capable DACs)",
    fmt_qobuz: "(FLAC streaming up to 24/192)",
    fmt_spotify: "(requires Premium account · 320 kbps)",
    fmt_upnp: "(network receivers & streamers)",
    dl_recommended: "Recommended",
    dl_any_distro: "Any Linux distribution",
    dl_rpm_type: "Native RPM package",
    dl_rpm_desc: "Full system integration for Fedora 40/41/42+ and RPM-based distributions.",
    dl_deb_desc: "Standard deb package with dependency resolution through apt.",
    dl_arch_desc: "Optimized binary package with zstandard compression for pacman.",
    dl_rpm_btn: "Download .rpm (905 KB)",
    dl_deb_btn: "Download .deb (333 KB)",
    dl_arch_btn: "Download .pkg.tar.zst (408 KB)",
    footer_tagline: "— Concept, design & direction by Miguel Ángel Esteban",
    footer_ai_note: "Code generated entirely with AI using Antigravity (Google DeepMind).",
    footer_kofi: "☕ Buy Me a Coffee (Ko-fi)",
    meta_description: "MyFlac is a free audiophile music player for Linux and GNOME: bit-perfect playback, Roon Server & Roon Bridge integration, official Qobuz Hi-Res and native Spotify streaming, UPnP / DLNA network streaming, native DSD, and synced lyrics.",
    btn_install: "Install MyFlac v0.4.0",
    btn_install_sub: "Flatpak · automatic updates",
    btn_other_packages: "RPM · DEB · Arch Linux",
    install_hint: "Opens in GNOME Software or Discover. Or from the terminal:",
    copy_btn: "Copy",
    dl_flatpak_desc: "Sandboxed and secure, with automatic updates from GNOME Software or Discover.",
    dl_flatpak_install: "Install with automatic updates",
    dl_flatpak_bundle: "or download the .flatpak package (12.0 MB)",
    page_title: "MyFlac — Bit-Perfect Hi-Res Music Player for Linux",
    meta_desc: "Native GTK4/Libadwaita audiophile music player featuring bit-perfect output, integrated Roon Server & Roon Bridge, official Qobuz Hi-Res and Spotify streaming, UPnP / DLNA casting, native DSD, and synced lyrics.",

    // Header
    nav_signal: "Signal Path",
    nav_about: "Why MyFlac",
    nav_features: "Features",
    nav_screenshots: "Screenshots",
    nav_formats: "Formats",
    nav_download: "Download",
    nav_faq: "Setup & FAQ",
    nav_kofi: "Buy Me a Coffee",

    // Hero
    hero_badge: "Version 0.4.0 • Roon Server & Bridge, Qobuz Hi-Res, Spotify & UPnP / DLNA",
    hero_title: "Your local music and streaming platforms in pristine fidelity",
    hero_subtitle: "A modern audiophile player for Linux and GNOME. Bit-perfect sound direct to your DAC, integrated Roon Server control and lossless Roon Bridge receiver, Qobuz Hi-Res and Spotify streaming, UPnP / DLNA casting, synchronized lyrics, and Wikipedia & Discogs insights.",
    telemetry_upnp: "Network Streamers",
    btn_download: "Download for Linux",
    btn_github: "View on GitHub",
    zoom_hint: "Click screenshot to expand in high resolution",

    // Signal Path
    signal_eyebrow: "Audio Architecture",
    signal_title: "Transparent, source-aware signal path end to end",
    signal_subtitle: "Every lossless sample travels untouched to your DAC or UPnP / DLNA streamer, while lossy sources like Spotify automatically adapt output routing and seamlessly restore your exclusive DAC afterward.",
    sig_node1_title: "Local Library, Roon, Qobuz Hi-Res & Spotify",
    sig_node1_desc: "Local or network (SMB / NFS) files in FLAC, WAV, AIFF, ALAC and DSD, Roon Core server with lossless Roon Bridge endpoint, official Qobuz Studio Master up to 24/192, and native Spotify browsing.",
    sig_node2_title: "Bit-Perfect Engine & Source-Aware Routing",
    sig_node2_desc: "Clean D-Bus negotiation with PipeWire / WirePlumber. Zero resampling or dither on lossless sources, with automatic context switching when using Spotify.",
    sig_node3_title: "Exclusive ALSA DAC or UPnP / DLNA",
    sig_node3_desc: "Direct hardware output to your DAC with integrated hardware volume control, or lossless network streaming to any UPnP / DLNA streamer, receiver, or amplifier.",

    // Why MyFlac
    about_eyebrow: "Engineering & Design",
    about_title: "Why MyFlac",
    about_subtitle: "Created for those who love mindful listening, savoring every instrument, and enjoying a visual experience that honors their audio gear.",

    card_tag_roon: "New · v0.4.0",
    card_tag_new: "Featured · Qobuz Studio Hi-Res",
    card_tag_spotify: "Spotify Premium",
    card_tag_upnp: "Network Audio",

    feat_roon_title: "Roon Server & Bit-Perfect Roon Bridge Endpoint",
    feat_roon_desc: "Turn your Linux desktop into both a native Roon Core controller and a lossless Roon Bridge audio endpoint with zero external daemons. Automatic SOOD LAN discovery, up to 24-bit / 192 kHz FLAC & PCM straight to your exclusive ALSA DAC, unified global search (local library plus linked Qobuz / TIDAL), playlists, and Live Radio.",

    feat_nav_title: "Original Release Year & Live Navigation",
    feat_nav_desc: "Sort any artist discography ascending or descending by true original release year (ignoring remaster dates), relevance, or title with sticky headers. Click any artist or album name to jump straight to its live view, and reopen MyFlac right on the last active service, album, and track.",

    feat_qobuz_title: "Official Qobuz Hi-Res Streaming",
    feat_qobuz_desc: "Browse and stream millions of studio master FLAC albums up to 24-bit / 192 kHz directly inside MyFlac. Genre filters, editorial releases, and personal favorites with seamless one-click web login.",

    feat_spotify_title: "Native Integrated Spotify",
    feat_spotify_desc: "Connect your Spotify Premium account in one click via browser OAuth to explore new releases, featured playlists, your personal playlists, and full paginated artist discographies with synced lyrics and encyclopedia cards. Requires a paid Spotify Premium subscription. Automatically suspends Bit-Perfect and UPnP on Spotify and restores your DAC afterward.",

    feat_upnp_title: "UPnP / DLNA Network Streaming",
    feat_upnp_desc: "Stream both your local music library and lossless streaming playback to any UPnP / DLNA compliant network receiver, streamer, or amplifier in lossless Hi-Res quality, with live transport control and real-time metadata.",

    feat_bitperfect_title: "Pure Bit-Perfect Audio & Native DSD",
    feat_bitperfect_desc: "Direct hardware output to your DAC via exclusive ALSA, negotiated with PipeWire so the system never loses the device. No resampling or dither, native DSD on capable DACs and volume handled by the DAC itself. The output selector always shows what really reaches it.",

    feat_lyrics_title: "Roon-Style Synced Lyrics",
    feat_lyrics_desc: "Automatic real-time lyrics (LRC) across your local library, Roon, Qobuz, and Spotify. Active lines scroll smoothly centered on screen, past lyrics dim gently, and clicking any line jumps immediately to that exact second.",

    feat_backdrop_title: "Libadwaita Design & Ten Theme Tones",
    feat_backdrop_desc: "Clean flat playback controls integrated natively with GNOME and ten easy-on-the-eyes tones: Warm Paper and Obsidian by default, plus Slate, Graphite, Sage, Midnight, Espresso or OLED, with optional artist backdrop blur.",

    feat_info_title: "Wikipedia & Discogs Insights",
    feat_info_desc: "Integrated tabs exploring the story behind the song, album, and artist: release year, label, musicians and producers credits, and liner notes, auto-translated to your language.",

    feat_views_title: "Three Views for Every Moment",
    feat_views_desc: "Dual-column browser to explore your music, 500×500 px floating Mini-Player for focused work, or the fullscreen Super-Player with phosphor oscilloscope.",

    feat_tray_title: "System Tray Control",
    feat_tray_desc: "Left-click opens a sleek popup with cover art and progress bar; right-click gives a full D-Bus menu, and scrolling the mouse wheel adjusts volume instantly.",

    // Gallery
    gallery_title: "Screenshot Gallery",
    gallery_subtitle: "Explore the different views and display modes of MyFlac.",
    tab_main: "Main Window",
    tab_super: "Super-Player",
    tab_mini: "Mini-Player",
    cap_main: "Main window: column browser (Artists / Albums), ambient backdrop blur, transport bar, and inspector panel with info cards and audiophile audio specs.",
    cap_super: "Fullscreen Super-Player: dynamic high-resolution artist photography, translucent synced lyrics panel, and floating HUD playback controls.",
    cap_mini: "Floating Mini-Player (500×500 px): clean album cover or interactive oscilloscope with auto-hiding controls on mouse hover.",

    // Formats
    formats_eyebrow: "Studio Standards",
    formats_title: "Multi-Format Support",
    formats_subtitle: "Seamlessly plays everyday audio formats, integrated streaming platforms, and demanding Hi-Res studio master standards.",

    // Download
    dl_title: "Download & Installation",
    dl_subtitle: "Choose the package tailored to your GNU/Linux distribution.",
    copied_text: "Copied!",
    copy_text: "Copy",

    // FAQ & Setup Guide
    faq_eyebrow: "Setup & Help",
    faq_title: "Service Configuration Guide & FAQ",
    faq_subtitle: "Step-by-step instructions to set up Roon, Qobuz Hi-Res, Spotify, Bit-Perfect DAC output, and UPnP / DLNA network streaming.",
    faq_q1: "How do I configure Roon Server and the Bit-Perfect Roon Bridge endpoint in MyFlac?",
    faq_a1_1: "1. Connect to your Roon Core: open the Roon tab in MyFlac and click Configure Roon. MyFlac automatically discovers your server on the LAN (SOOD UDP 9003), or you can enter its IP and port (default 9330).",
    faq_a1_2: "2. Authorize the extension: in the official Roon app, open Settings → Extensions and click Enable next to «MyFlac Hi-Res Player».",
    faq_a1_3: "3. Enable the «MyFlac» audio zone: in Roon go to Settings → Setup and turn on «Enable Squeezebox Support». Then open Settings → Audio, find «MyFlac» under Squeezebox, and click Enable. MyFlac will now stream your Roon library, linked Qobuz or TIDAL accounts, and Live Radio in lossless FLAC/PCM up to 24-bit / 192 kHz straight to your Bit-Perfect DAC with oscilloscope, lyrics, and encyclopedia cards.",
    faq_q2: "How do I sign in and stream Qobuz Hi-Res?",
    faq_a2_1: "MyFlac includes built-in Qobuz support with zero developer keys to configure manually. Open the Qobuz tab and click Sign in using your email/password or the embedded web login window.",
    faq_a2_2: "Everything is bundled out of the box in Flatpak; on native packages (RPM, DEB, Arch), install webkitgtk-6.0 (gir1.2-webkit-6.0) if you sign in via Google or Apple SSO. Playback streams Studio Master FLAC up to 24-bit / 192 kHz to both exclusive ALSA DACs and UPnP / DLNA streamers.",
    faq_q3: "What are the requirements for integrated Spotify and how does it interact with Bit-Perfect?",
    faq_a3_1: "An active Spotify Premium subscription is required. Open the Spotify tab and click Sign in to authorize your account in one click via OAuth 2.0 PKCE in your browser. Flatpak bundles everything; on native packages make sure yt-dlp is installed.",
    faq_a3_2: "While playing Spotify (320 kbps), MyFlac automatically suspends Bit-Perfect exclusive mode and UPnP / DLNA outputs so audio routes cleanly through the system mixer without altering your saved settings, then restores your exclusive DAC or network streamer as soon as you return to your local library, Roon, or Qobuz.",
    faq_q4: "How do I enable Bit-Perfect exclusive mode, hardware DAC volume, and native DSD?",
    faq_a4_1: "Click the speaker icon on the transport bar, select your USB or PCI DAC (not «System Default»), and enable Bit-Perfect Exclusive Mode (or press Ctrl+E). The preference is remembered per DAC.",
    faq_a4_2: "MyFlac negotiates clean device handoff with PipeWire / WirePlumber via ReserveDevice1: samples travel untouched at 0 dB with automatic sample-rate switching (44.1 to 384 kHz or native DSD_U32_BE), hardware mixer attenuation inside the DAC when supported, and automatic release back to the desktop after 10 seconds paused.",
    faq_q5: "How do I stream to a UPnP / DLNA network receiver or amplifier?",
    faq_a5_1: "Ensure your Linux PC and network streamer or amplifier are on the same LAN. Discovered UPnP / DLNA renderers appear automatically in MyFlac's audio output selector—pick yours to cast local files and lossless Qobuz streams.",
    faq_a5_2: "Firewall tip: UPnP renderers pull the audio stream back from MyFlac's temporary HTTP server. If the track title appears on your streamer's screen but playback stays at 0:00, allow incoming LAN connections in your firewall (firewalld or ufw).",
    faq_tag_lib: "Library",
    faq_q6: "How do I add local folders or a NAS (SMB / NFS) and hide unused streaming tabs?",
    faq_a6_1: "Open Preferences (Ctrl+,) → Library to add as many local folders or mounted network shares (SMB / CIFS or NFS) as you like. Cover art, lyrics, and session restore run asynchronously so network drives never freeze the interface.",
    faq_a6_2: "If you only use your local collection or specific platforms, go to Preferences → General → Streaming Services and toggle off Qobuz, Roon, or Spotify in one click.",
    faq_tag_ui: "Navigation",
    faq_q7: "How do original-year sorting, live artist/album links, and session restore work?",
    faq_a7_1: "Inside any artist's discography view you can sort ascending or descending by Year (always prioritizing the album's true original release year rather than remaster or reissue dates), Relevance, or Title while keeping the artist header pinned at the top.",
    faq_a7_2: "You can also click any artist or album name in the bottom player bar, album header, or right-hand inspector panel to jump straight to all their albums or tracks with live orange playing indicators—and reopening MyFlac automatically restores the exact service, album, and track where you left off.",
    faq_q8: "Should I install the Flatpak or my distribution's native package?",
    faq_a8_1: "We recommend the official Flatpak on any distribution: it bundles every dependency out of the box, comes pre-configured for direct ALSA DAC access (/dev/snd) and your Music folder, and receives automatic updates via GNOME Software or Discover.",
    faq_a8_2: "If you prefer native package manager integration, lightweight .rpm (Fedora / RHEL / openSUSE), .deb (Debian / Ubuntu), and .pkg.tar.zst (Arch / Manjaro / EndeavourOS) packages are published with every release."
  },

  ca: {
    fmt_roon: "(receptor FLAC/PCM fins a 24/192)",
    fmt_flac: "(fins a 24-bit / 384 kHz)",
    fmt_wav: "(PCM sense compressió)",
    fmt_dsd: "(DSF / DFF — natiu en DAC compatibles)",
    fmt_qobuz: "(FLAC streaming fins a 24/192)",
    fmt_spotify: "(requereix compte Premium · 320 kbps)",
    fmt_upnp: "(receptors i streamers de xarxa)",
    dl_recommended: "Recomanat",
    dl_any_distro: "Qualsevol distribució Linux",
    dl_rpm_type: "Paquet RPM natiu",
    dl_rpm_desc: "Integració completa amb el sistema per a Fedora 40/41/42+ i distribucions RPM.",
    dl_deb_desc: "Paquet deb estàndard amb resolució de dependències mitjançant apt.",
    dl_arch_desc: "Paquet binari optimitzat amb compressió zstandard per a pacman.",
    dl_rpm_btn: "Descarregar .rpm (905 KB)",
    dl_deb_btn: "Descarregar .deb (333 KB)",
    dl_arch_btn: "Descarregar .pkg.tar.zst (408 KB)",
    footer_tagline: "— Idea, disseny i direcció de Miguel Ángel Esteban",
    footer_ai_note: "Codi generat íntegrament amb IA mitjançant Antigravity (Google DeepMind).",
    footer_kofi: "☕ Dona'm argo! (Ko-fi)",
    meta_description: "MyFlac és un reproductor de música audiòfil i gratuït per a Linux i GNOME: so bit-perfect, integració amb Roon Server i Roon Bridge, streaming de Qobuz Hi-Res i Spotify, emissió UPnP / DLNA, DSD natiu i lletres sincronitzades.",
    btn_install: "Instal·lar MyFlac v0.4.0",
    btn_install_sub: "Flatpak · actualitzacions automàtiques",
    btn_other_packages: "RPM · DEB · Arch Linux",
    install_hint: "S'obre a GNOME Programari o Discover. També des del terminal:",
    copy_btn: "Copiar",
    dl_flatpak_desc: "Instal·lació aïllada i segura, amb actualitzacions automàtiques des de GNOME Programari o Discover.",
    dl_flatpak_install: "Instal·lar amb actualitzacions automàtiques",
    dl_flatpak_bundle: "o descarrega el paquet .flatpak (12.0 MB)",
    page_title: "MyFlac — Reproductor de música Hi-Res i Bit-Perfect per a Linux",
    meta_desc: "Reproductor audiòfil natiu GTK4/Libadwaita amb so bit-perfect, Roon Server i Roon Bridge integrat, streaming de Qobuz Hi-Res i Spotify, emissió UPnP / DLNA, DSD natiu i lletres sincronitzades.",

    // Header
    nav_signal: "Ruta de Senyal",
    nav_about: "Per què MyFlac",
    nav_features: "Característiques",
    nav_screenshots: "Captures",
    nav_formats: "Formats",
    nav_download: "Descarregar",
    nav_faq: "Guia i FAQ",
    nav_kofi: "Dona'm argo!",

    // Hero
    hero_badge: "Versió 0.4.0 • Roon Server & Bridge, Qobuz Hi-Res, Spotify i UPnP / DLNA",
    hero_title: "La teva música local i les teves plataformes de streaming amb la màxima fidelitat",
    hero_subtitle: "Un reproductor audiòfil modern per a Linux i GNOME. So bit-perfect directe al teu DAC, integració amb Roon Server i receptor Roon Bridge sense pèrdues, Qobuz Hi-Res i Spotify integrats, emissió UPnP / DLNA, lletres sincronitzades i fitxes de Wikipedia i Discogs.",
    telemetry_upnp: "Streamers de Xarxa",
    btn_download: "Descarregar per a Linux",
    btn_github: "Codi a GitHub",
    zoom_hint: "Fes clic a la captura per ampliar en alta resolució",

    // Signal Path
    signal_eyebrow: "Arquitectura d'Àudio",
    signal_title: "Ruta de senyal transparent i intel·ligent segons cada font",
    signal_subtitle: "Cada mostra sense pèrdues viatja intacta fins al teu DAC o streamer UPnP / DLNA, i en usar fonts amb compressió com Spotify el motor adapta la sortida automàticament i restaura el teu DAC exclusiu en tornar.",
    sig_node1_title: "Col·lecció Local, Roon, Qobuz Hi-Res i Spotify",
    sig_node1_desc: "Fitxers locals o en xarxa (SMB / NFS) en FLAC, WAV, AIFF, ALAC i DSD, servidor Roon Core amb pont Roon Bridge sense pèrdues, catàleg oficial de Qobuz Studio Master fins a 24/192 i exploració nativa de Spotify.",
    sig_node2_title: "Motor Bit-Perfect i Gestió per Font",
    sig_node2_desc: "Negociació neta amb PipeWire / WirePlumber per D-Bus. Sense remostreig ni dither en fonts sense pèrdues, i commutació automàtica intel·ligent en alternar amb Spotify.",
    sig_node3_title: "DAC per ALSA Exclusiu o UPnP / DLNA",
    sig_node3_desc: "Sortida directa per maquinari al DAC amb control de volum integrat, o enviament sense pèrdues per xarxa a qualsevol streamer, receptor o amplificador UPnP / DLNA.",

    // Why MyFlac
    about_eyebrow: "Enginyeria i Disseny",
    about_title: "Per què MyFlac",
    about_subtitle: "Dissenyat pensant en qui estima escoltar música amb calma, apreciar cada instrument i gaudir d'una experiència visual a l'alçada del seu equip.",

    card_tag_roon: "Nou · v0.4.0",
    card_tag_new: "Destacat · Qobuz Studio Hi-Res",
    card_tag_spotify: "Spotify Premium",
    card_tag_upnp: "Àudio en Xarxa",

    feat_roon_title: "Roon Server i Receptor Bit-Perfect Roon Bridge",
    feat_roon_desc: "Converteix el teu equip Linux en comandament natiu de Roon Core i receptor d'àudio sense pèrdues Roon Bridge alhora, sense dimonis externs. Autodescobriment SOOD en xarxa local, flux FLAC i PCM fins a 24-bit / 192 kHz directe al teu DAC exclusiu ALSA, cerca global unificada (biblioteca local i Qobuz / TIDAL a Roon), playlists i Live Radio.",

    feat_nav_title: "Any Original i Navegació Viva",
    feat_nav_desc: "Ordena les discografies de qualsevol artista en sentit ascendent o descendent pel seu any real de publicació original (ignorant reedicions), rellevància o títol amb capçaleres fixes. Fes clic en qualsevol artista o àlbum per saltar a la seva fitxa en viu i reprèn en obrir exactament l'últim servei, disc i cançó.",

    feat_qobuz_title: "Streaming Oficial Qobuz Hi-Res",
    feat_qobuz_desc: "Accedeix al catàleg oficial de Qobuz en qualitat FLAC fins a 24-bit / 192 kHz directament des de MyFlac. Explora per gèneres, novetats i llançaments destacats, gestiona els teus àlbums preferits i reprodueix amb sortida Bit-Perfect en un sol clic.",

    feat_spotify_title: "Spotify Integrat Natiu",
    feat_spotify_desc: "Connecta el teu compte Spotify Premium en un clic per OAuth i explora novetats, llistes destacades, les teves playlists i discografies completes paginades amb lletres sincronitzades i fitxes enciclopèdiques. Requereix subscripció de pagament (Spotify Premium). Desactiva automàticament Bit-Perfect i sortides remotes a Spotify i restaura el teu DAC en tornar.",

    feat_upnp_title: "Emissió en Xarxa UPnP / DLNA",
    feat_upnp_desc: "Envia la teva música local i les reproduccions en streaming sense pèrdues a qualsevol receptor, amplificador o streamer de xarxa compatible amb UPnP / DLNA amb qualitat Hi-Res i control de transport directe.",

    feat_bitperfect_title: "So Pur Bit-Perfect i DSD Natiu",
    feat_bitperfect_desc: "Accés directe per maquinari al teu DAC mitjançant ALSA exclusiu, negociat amb PipeWire sense que el sistema perdi el dispositiu. Sense remostreig ni dither, DSD natiu als DAC compatibles i volum controlat al mateix DAC. El selector et diu en tot moment què hi arriba realment.",

    feat_lyrics_title: "Lletres Sincronitzades estil Roon",
    feat_lyrics_desc: "Descàrrega automàtica de lletres sincronitzades (LRC) per a la teva música local, Roon, Qobuz i Spotify. El text avança vers a vers centrat en pantalla, s'atenua en passar i pots fer clic en qualsevol línia per saltar a aquell segon exacte.",

    feat_backdrop_title: "Disseny Libadwaita i Deu Tons de Tema",
    feat_backdrop_desc: "Controls de transport plans integrats nativament amb GNOME i deu tons pensats per llegir sense fatiga: Paper càlid i Obsidiana per defecte, més Pissarra, Grafit, Sàlvia, Mitjanit, Espresso o OLED, amb fons opcional de l'artista.",

    feat_info_title: "Fitxes de Wikipedia i Discogs",
    feat_info_desc: "Pestanyes integrades per explorar la història del tema, el disc i l'artista: any, segell, crèdits de músics i productors, i notes d'edició, traduïdes automàticament al teu idioma.",

    feat_views_title: "Tres Vistes per a Cada Moment",
    feat_views_desc: "Navegador per columnes per explorar la teva col·lecció, Mini-Reproductor flotant de 500×500 px per treballar sense distraccions, o el Super-Reproductor a pantalla completa amb oscil·loscopi fòsfor.",

    feat_tray_title: "Icona a la Safata del Sistema",
    feat_tray_desc: "Un clic esquerre obre una elegant finestreta amb caràtula i barra de progrés; el clic dret ofereix un menú D-Bus complet, i la roda del ratolí ajusta el volum a l'instant.",

    // Gallery
    gallery_title: "Galeria de Captures",
    gallery_subtitle: "Descobreix les diferents interfícies i modes de visualització de MyFlac.",
    tab_main: "Finestra Principal",
    tab_super: "Super-Reproductor",
    tab_mini: "Mini-Reproductor",
    cap_main: "Finestra principal: navegador per columnes (Artistes / Àlbums), fons ambiental desenfocat, barra de transport i panell inspector amb fitxes i especificacions audiòfiles.",
    cap_super: "Super-Reproductor a pantalla completa: fons dinàmic amb fotografia en alta resolució de l'artista, targeta translúcida de lletres sincronitzades i controls flotants.",
    cap_mini: "Mini-Reproductor flotant (500×500 px): caràtula neta o amb oscil·loscopi interactiu i controls HUD auto-ocultables que apareixen en passar el ratolí.",

    // Formats
    formats_eyebrow: "Estàndards d'Estudi",
    formats_title: "Suport Multiformat",
    formats_subtitle: "Reprodueix amb total facilitat els formats d'àudio més populars, les plataformes de streaming integrades i els estàndards Hi-Res més exigents.",

    // Download
    dl_title: "Descàrrega i Instal·lació",
    dl_subtitle: "Tria el paquet adequat per a la teva distribució GNU/Linux.",
    copied_text: "Copiat!",
    copy_text: "Copiar",

    // FAQ & Setup Guide
    faq_eyebrow: "Configuració i Ajuda",
    faq_title: "Guia de Serveis i Preguntes Freqüents",
    faq_subtitle: "Com configurar pas a pas Roon, Qobuz Hi-Res, Spotify, el teu DAC en mode Bit-Perfect i l'emissió en xarxa UPnP / DLNA.",
    faq_q1: "Com configuro Roon Server i el receptor Bit-Perfect Roon Bridge a MyFlac?",
    faq_a1_1: "1. Connecta amb el teu Roon Core: obre la pestanya Roon a MyFlac i prem Configurar Roon. MyFlac detectarà automàticament el servidor a la xarxa local (SOOD UDP 9003) o pots escriure la seva IP i port (9330 per defecte).",
    faq_a1_2: "2. Autoritza l'extensió: a l'app oficial de Roon entra a Ajustaments → Extensions i prem Activar (Enable) al costat de «MyFlac Hi-Res Player».",
    faq_a1_3: "3. Habilita la zona d'àudio «MyFlac»: a Roon ves a Ajustaments → Configuració i activa «Permetre compatibilitat amb Squeezebox». Després entra a Ajustaments → Àudio, cerca «MyFlac» al bloc Squeezebox i prem Activar. Des d'aquell moment MyFlac reproduirà la teva biblioteca de Roon, els comptes vinculats de Qobuz o TIDAL i Live Radio en FLAC/PCM fins a 24-bit / 192 kHz directament pel teu DAC Bit-Perfect, amb oscil·loscopi, lletres i fitxes.",
    faq_q2: "Com inicio sessió i reprodueixo a Qobuz Hi-Res?",
    faq_a2_1: "MyFlac inclou suport directe per a Qobuz sense necessitat de configurar claus ni credencials de desenvolupador manualment. Només cal obrir la pestanya Qobuz i prémer Inicia sessió amb el teu correu/contrasenya o mitjançant la finestra web integrada.",
    faq_a2_2: "A Flatpak tot ve inclòs de sèrie; si fas servir paquets natius (RPM, DEB o Arch) i inicies sessió amb compte de Google o Apple, instal·la el paquet opcional webkitgtk-6.0 (gir1.2-webkit-6.0). La reproducció arriba a qualitat Studio Master FLAC fins a 24-bit / 192 kHz tant per sortida exclusiva ALSA com per streamers UPnP / DLNA.",
    faq_q3: "Quins requisits té Spotify integrat i què passa amb el mode Bit-Perfect?",
    faq_a3_1: "Requereix una subscripció activa a Spotify Premium. Obre la pestanya Spotify i prem Inicia sessió: s'obrirà el teu navegador habitual per autoritzar el compte de forma segura per OAuth 2.0 PKCE en un clic. A Flatpak ve tot inclòs; en paquets natius assegura't de tenir instal·lat yt-dlp.",
    faq_a3_2: "Mentre uses Spotify (320 kbps), MyFlac suspèn automàticament el mode exclusiu Bit-Perfect i les sortides UPnP / DLNA per encaminar l'àudio pel mesclador del sistema sense tocar les teves preferències, i restaura el teu DAC exclusiu o streamer de xarxa tan bon punt tornes a la biblioteca local, Roon o Qobuz.",
    faq_q4: "Com activo el mode exclusiu Bit-Perfect, el volum maquinari del DAC i el DSD natiu?",
    faq_a4_1: "Prem la icona de l'altaveu a la barra de reproducció, tria el teu DAC USB o PCI (no pas la sortida «Predeterminada del sistema») i activa l'interruptor Mode exclusiu Bit-Perfect (o prem Ctrl+E). Pots deixar-lo activat per dispositiu.",
    faq_a4_2: "MyFlac negocia la reserva neta del DAC amb PipeWire / WirePlumber mitjançant ReserveDevice1: envia les mostres intactes a 0 dB canviant automàticament de freqüència (44.1 a 384 kHz o DSD_U32_BE natiu), controla el volum intern del propi DAC si en disposa i retorna la targeta a l'escriptori després de 10 segons en pausa.",
    faq_q5: "Com envio música al meu streamer o amplificador UPnP / DLNA en xarxa?",
    faq_a5_1: "Connecta l'ordinador Linux i el receptor, amplificador o streamer a la mateixa xarxa local. En obrir el selector de sortida d'àudio a MyFlac apareixeran automàticament els dispositius UPnP / DLNA descoberts: selecciona'l per enviar pistes locals i streaming de Qobuz sense pèrdues.",
    faq_a5_2: "Consell de tallafoc: a UPnP és el propi streamer qui descarrega el flux d'àudio des del servidor HTTP temporal de MyFlac. Si veus que el receptor rep la pista però es queda a 0:00, permet les connexions entrants des de la teva xarxa local al teu tallafoc (firewalld o ufw).",
    faq_tag_lib: "Biblioteca",
    faq_q6: "Com afegeixo carpetes locals o un NAS (SMB / NFS) i oculto els serveis que no faig servir?",
    faq_a6_1: "Obre Preferències (Ctrl+,) → Biblioteca per afegir tantes carpetes locals o recursos compartits muntats per xarxa (SMB / CIFS o NFS) com vulguis. Les caràtules, lletres i restauració de sessió es llegeixen en segon pla perquè les unitats en xarxa mai congelin la interfície.",
    faq_a6_2: "Si només uses la col·lecció local o únicament alguns serveis, ves a Preferències → General → Serveis de Streaming i desactiva amb un clic les pestanyes de Qobuz, Roon o Spotify que no vulguis veure a la barra superior.",
    faq_tag_ui: "Navegació",
    faq_q7: "Com funciona l'ordenació per any original i els enllaços ràpids a l'artista o àlbum?",
    faq_a7_1: "A la vista de discografia de qualsevol artista disposes de selectors per ordenar en sentit ascendent o descendent per Any (prioritzant sempre l'any real en què es va publicar originalment l'àlbum i no el de la seva reedició o remaster), Rellevància o Títol, mantenint fixa la capçalera en desplaçar-te.",
    faq_a7_2: "A més, pots prémer sobre el nom de l'artista o de l'àlbum a la barra inferior, a la capçalera del disc o al panell dret per anar directament a tots els seus discos o cançons amb ressaltat taronja en viu, i en tornar a obrir MyFlac es restaura automàticament l'últim servei, àlbum i tema on ho vas deixar.",
    faq_q8: "Quin paquet és recomanable instal·lar: Flatpak o el paquet natiu de la meva distribució?",
    faq_a8_1: "Recomanem el paquet Flatpak oficial a qualsevol distribució: inclou totes les dependències llestes per usar, té permisos configurats per accedir directament al teu DAC ALSA (/dev/snd) i a la carpeta de música, i rep actualitzacions automàtiques des de GNOME Programari o Discover.",
    faq_a8_2: "Si prefereixes integració directa amb el gestor de paquets del sistema, tens paquets natius lleugers .rpm (Fedora / RHEL / openSUSE), .deb (Debian / Ubuntu) i .pkg.tar.zst (Arch / Manjaro / EndeavourOS) a cada llançament."
  },
  fr: {
    fmt_roon: "(récepteur FLAC/PCM jusqu'à 24/192)",
    fmt_flac: "(jusqu'à 24 bits / 384 kHz)",
    fmt_wav: "(PCM non compressé)",
    fmt_dsd: "(DSF / DFF — natif sur les DAC compatibles)",
    fmt_qobuz: "(streaming FLAC jusqu'à 24/192)",
    fmt_spotify: "(compte Premium requis · 320 kbit/s)",
    fmt_upnp: "(récepteurs et lecteurs réseau)",
    dl_recommended: "Recommandé",
    dl_any_distro: "Toutes les distributions Linux",
    dl_rpm_type: "Paquet RPM natif",
    dl_rpm_desc: "Intégration complète au système pour Fedora 40/41/42+ et les distributions basées sur RPM.",
    dl_deb_desc: "Paquet deb standard, avec résolution des dépendances par apt.",
    dl_arch_desc: "Paquet binaire optimisé, compressé avec zstandard, pour pacman.",
    dl_rpm_btn: "Télécharger le .rpm (905 Ko)",
    dl_deb_btn: "Télécharger le .deb (333 Ko)",
    dl_arch_btn: "Télécharger le .pkg.tar.zst (408 Ko)",
    footer_tagline: "— Concept, design et direction : Miguel Ángel Esteban",
    footer_ai_note: "Code entièrement généré par IA avec Antigravity (Google DeepMind).",
    footer_kofi: "☕ Offrez-moi un café (Ko-fi)",
    meta_description: "MyFlac est un lecteur de musique audiophile gratuit pour Linux et GNOME : lecture bit-perfect, intégration de Roon Server et Roon Bridge, streaming officiel Qobuz Hi-Res et Spotify natif, diffusion réseau UPnP / DLNA, DSD natif et paroles synchronisées.",
    btn_install: "Installer MyFlac v0.4.0",
    btn_install_sub: "Flatpak · mises à jour automatiques",
    btn_other_packages: "RPM · DEB · Arch Linux",
    install_hint: "S'ouvre dans GNOME Logiciels ou Discover. Ou depuis le terminal :",
    copy_btn: "Copier",
    dl_flatpak_desc: "Isolé et sécurisé, avec mises à jour automatiques depuis GNOME Logiciels ou Discover.",
    dl_flatpak_install: "Installer avec mises à jour automatiques",
    dl_flatpak_bundle: "ou télécharger le paquet .flatpak (12,0 Mo)",
    page_title: "MyFlac — Lecteur de musique Hi-Res bit-perfect pour Linux",
    meta_desc: "Lecteur audiophile natif GTK4/Libadwaita : sortie bit-perfect, Roon Server et Roon Bridge intégrés, streaming officiel Qobuz Hi-Res et Spotify, diffusion UPnP / DLNA, DSD natif et paroles synchronisées.",
    nav_signal: "Chemin du signal",
    nav_about: "Pourquoi MyFlac",
    nav_features: "Fonctionnalités",
    nav_screenshots: "Captures",
    nav_formats: "Formats",
    nav_download: "Télécharger",
    nav_faq: "Guide et FAQ",
    nav_kofi: "Offrez-moi un café",
    hero_badge: "Version 0.4.0 • Roon Server & Bridge, Qobuz Hi-Res, Spotify et UPnP / DLNA",
    hero_title: "Votre musique locale et vos plateformes de streaming en fidélité intacte",
    hero_subtitle: "Un lecteur audiophile moderne pour Linux et GNOME. Son bit-perfect directement vers votre DAC, contrôle intégré de Roon Server et récepteur Roon Bridge sans perte, streaming Qobuz Hi-Res et Spotify, diffusion UPnP / DLNA, paroles synchronisées et fiches Wikipedia et Discogs.",
    telemetry_upnp: "Lecteurs réseau",
    btn_download: "Télécharger pour Linux",
    btn_github: "Voir sur GitHub",
    zoom_hint: "Cliquez sur la capture pour l'agrandir en haute résolution",
    signal_eyebrow: "Architecture audio",
    signal_title: "Un chemin du signal transparent et adapté à chaque source, de bout en bout",
    signal_subtitle: "Chaque échantillon sans perte arrive intact à votre DAC ou à votre lecteur UPnP / DLNA ; les sources avec perte comme Spotify adaptent automatiquement la sortie, puis votre DAC exclusif est rétabli de façon transparente.",
    sig_node1_title: "Bibliothèque locale, Roon, Qobuz Hi-Res et Spotify",
    sig_node1_desc: "Fichiers locaux ou réseau (SMB / NFS) en FLAC, WAV, AIFF, ALAC et DSD, serveur Roon Core avec récepteur Roon Bridge sans perte, Qobuz Studio Master officiel jusqu'à 24/192 et navigation Spotify native.",
    sig_node2_title: "Moteur bit-perfect et routage selon la source",
    sig_node2_desc: "Négociation D-Bus propre avec PipeWire / WirePlumber. Aucun rééchantillonnage ni dither sur les sources sans perte, avec changement de contexte automatique lors de l'écoute de Spotify.",
    sig_node3_title: "DAC ALSA exclusif ou UPnP / DLNA",
    sig_node3_desc: "Sortie matérielle directe vers votre DAC avec contrôle du volume matériel intégré, ou streaming réseau sans perte vers tout lecteur, récepteur ou amplificateur UPnP / DLNA.",
    about_eyebrow: "Ingénierie et design",
    about_title: "Pourquoi MyFlac",
    about_subtitle: "Conçu pour ceux qui aiment l'écoute attentive, savourer chaque instrument et profiter d'une expérience visuelle à la hauteur de leur matériel audio.",
    card_tag_roon: "Nouveau · v0.4.0",
    card_tag_new: "À la une · Qobuz Studio Hi-Res",
    card_tag_spotify: "Spotify Premium",
    card_tag_upnp: "Audio en réseau",
    feat_roon_title: "Roon Server et récepteur Roon Bridge bit-perfect",
    feat_roon_desc: "Transformez votre bureau Linux à la fois en contrôleur Roon Core natif et en récepteur audio Roon Bridge sans perte, sans aucun démon externe. Découverte automatique SOOD sur le réseau local, FLAC et PCM jusqu'à 24 bits / 192 kHz directement vers votre DAC ALSA exclusif, recherche globale unifiée (bibliothèque locale et Qobuz / TIDAL associés), playlists et Live Radio.",
    feat_nav_title: "Année de sortie originale et navigation directe",
    feat_nav_desc: "Triez la discographie de n'importe quel artiste par ordre croissant ou décroissant selon la véritable année de sortie originale (sans tenir compte des remasters), la pertinence ou le titre, avec en-têtes fixes. Cliquez sur un nom d'artiste ou d'album pour ouvrir directement sa vue, et rouvrez MyFlac sur le dernier service, album et morceau actifs.",
    feat_qobuz_title: "Streaming officiel Qobuz Hi-Res",
    feat_qobuz_desc: "Parcourez et écoutez des millions d'albums FLAC en qualité studio jusqu'à 24 bits / 192 kHz directement dans MyFlac. Filtres par genre, sélections éditoriales et favoris personnels, avec connexion web en un clic.",
    feat_spotify_title: "Spotify intégré nativement",
    feat_spotify_desc: "Connectez votre compte Spotify Premium en un clic via OAuth dans le navigateur pour explorer les nouveautés, les playlists à la une, vos playlists et les discographies complètes des artistes, avec paroles synchronisées et fiches encyclopédiques. Nécessite un abonnement Spotify Premium payant. Le mode bit-perfect et l'UPnP sont suspendus automatiquement pendant Spotify, puis votre DAC est rétabli.",
    feat_upnp_title: "Streaming réseau UPnP / DLNA",
    feat_upnp_desc: "Diffusez votre bibliothèque locale comme vos streams sans perte vers tout récepteur, lecteur ou amplificateur réseau compatible UPnP / DLNA, en qualité Hi-Res sans perte, avec contrôle de lecture en direct et métadonnées en temps réel.",
    feat_bitperfect_title: "Audio bit-perfect pur et DSD natif",
    feat_bitperfect_desc: "Sortie matérielle directe vers votre DAC via ALSA en mode exclusif, négociée avec PipeWire pour que le système ne perde jamais le périphérique. Ni rééchantillonnage ni dither, DSD natif sur les DAC compatibles et volume géré par le DAC lui-même. Le sélecteur de sortie indique toujours ce qui lui parvient réellement.",
    feat_lyrics_title: "Paroles synchronisées façon Roon",
    feat_lyrics_desc: "Paroles automatiques en temps réel (LRC) pour votre bibliothèque locale, Roon, Qobuz et Spotify. La ligne active défile en douceur au centre de l'écran, les lignes passées s'estompent, et un clic sur une ligne amène la lecture à cette seconde précise.",
    feat_backdrop_title: "Design Libadwaita et dix tons de thème",
    feat_backdrop_desc: "Commandes de lecture épurées, intégrées nativement à GNOME, et dix tons reposants pour les yeux : Warm Paper et Obsidian par défaut, plus Slate, Graphite, Sage, Midnight, Espresso ou OLED, avec arrière-plan flouté de l'artiste en option.",
    feat_info_title: "Fiches Wikipedia et Discogs",
    feat_info_desc: "Des onglets intégrés pour découvrir l'histoire du morceau, de l'album et de l'artiste : année de sortie, label, crédits des musiciens et producteurs, et notes de pochette, traduits automatiquement dans votre langue.",
    feat_views_title: "Trois vues pour chaque moment",
    feat_views_desc: "Navigateur à deux colonnes pour explorer votre musique, Mini-Player flottant de 500×500 px pour travailler concentré, ou Super-Player plein écran avec oscilloscope à phosphore.",
    feat_tray_title: "Contrôle depuis la zone de notification",
    feat_tray_desc: "Un clic gauche ouvre une fenêtre élégante avec pochette et barre de progression ; un clic droit affiche un menu D-Bus complet, et la molette de la souris règle le volume instantanément.",
    gallery_title: "Galerie de captures",
    gallery_subtitle: "Découvrez les différentes vues et modes d'affichage de MyFlac.",
    tab_main: "Fenêtre principale",
    tab_super: "Super-Player",
    tab_mini: "Mini-Player",
    cap_main: "Fenêtre principale : navigateur en colonnes (Artistes / Albums), arrière-plan flouté d'ambiance, barre de lecture et panneau d'inspection avec fiches d'information et caractéristiques audio.",
    cap_super: "Super-Player plein écran : photos d'artiste dynamiques en haute résolution, panneau translucide de paroles synchronisées et commandes de lecture flottantes.",
    cap_mini: "Mini-Player flottant (500×500 px) : pochette épurée ou oscilloscope interactif, avec commandes qui se masquent automatiquement et apparaissent au survol de la souris.",
    formats_eyebrow: "Standards studio",
    formats_title: "Prise en charge multiformat",
    formats_subtitle: "Lit sans effort les formats audio courants, les plateformes de streaming intégrées et les standards studio Hi-Res les plus exigeants.",
    dl_title: "Téléchargement et installation",
    dl_subtitle: "Choisissez le paquet adapté à votre distribution GNU/Linux.",
    copied_text: "Copié !",
    copy_text: "Copier",
    faq_eyebrow: "Configuration et aide",
    faq_title: "Guide de configuration des services et FAQ",
    faq_subtitle: "Instructions pas à pas pour configurer Roon, Qobuz Hi-Res, Spotify, la sortie DAC bit-perfect et le streaming réseau UPnP / DLNA.",
    faq_q1: "Comment configurer Roon Server et le récepteur Roon Bridge bit-perfect dans MyFlac ?",
    faq_a1_1: "1. Connectez-vous à votre Roon Core : ouvrez l'onglet Roon dans MyFlac et cliquez sur « Configure Roon ». MyFlac détecte automatiquement votre serveur sur le réseau local (SOOD UDP 9003), ou vous pouvez saisir son adresse IP et son port (9330 par défaut).",
    faq_a1_2: "2. Autorisez l'extension : dans l'application officielle Roon, ouvrez Paramètres → Extensions et cliquez sur Activer (Enable) à côté de « MyFlac Hi-Res Player ».",
    faq_a1_3: "3. Activez la zone audio « MyFlac » : dans Roon, allez dans Paramètres → Configuration et activez « Enable Squeezebox Support ». Ouvrez ensuite Paramètres → Audio, repérez « MyFlac » sous Squeezebox et cliquez sur Activer. MyFlac diffusera alors votre bibliothèque Roon, vos comptes Qobuz ou TIDAL associés et Live Radio en FLAC/PCM sans perte jusqu'à 24 bits / 192 kHz, directement vers votre DAC bit-perfect, avec oscilloscope, paroles et fiches encyclopédiques.",
    faq_q2: "Comment me connecter et écouter Qobuz Hi-Res ?",
    faq_a2_1: "MyFlac intègre Qobuz sans aucune clé de développeur à configurer. Ouvrez l'onglet Qobuz et cliquez sur « Sign in » avec votre e-mail et votre mot de passe, ou via la fenêtre de connexion web intégrée.",
    faq_a2_2: "Avec le Flatpak, tout est inclus d'origine ; avec les paquets natifs (RPM, DEB, Arch), installez webkitgtk-6.0 (gir1.2-webkit-6.0) si vous vous connectez via Google ou Apple. La lecture diffuse du FLAC Studio Master jusqu'à 24 bits / 192 kHz vers les DAC ALSA exclusifs comme vers les lecteurs UPnP / DLNA.",
    faq_q3: "Quelles sont les conditions pour utiliser Spotify, et comment cela fonctionne-t-il avec le mode bit-perfect ?",
    faq_a3_1: "Un abonnement Spotify Premium actif est requis. Ouvrez l'onglet Spotify et cliquez sur « Sign in » pour autoriser votre compte en un clic via OAuth 2.0 PKCE dans votre navigateur. Le Flatpak inclut tout le nécessaire ; avec les paquets natifs, vérifiez que yt-dlp est installé.",
    faq_a3_2: "Pendant la lecture de Spotify (320 kbit/s), MyFlac suspend automatiquement le mode exclusif bit-perfect et les sorties UPnP / DLNA pour que le son passe proprement par le mixeur du système, sans modifier vos réglages enregistrés, puis rétablit votre DAC exclusif ou votre lecteur réseau dès que vous revenez à votre bibliothèque locale, à Roon ou à Qobuz.",
    faq_q4: "Comment activer le mode exclusif bit-perfect, le volume matériel du DAC et le DSD natif ?",
    faq_a4_1: "Cliquez sur l'icône du haut-parleur dans la barre de lecture, choisissez votre DAC USB ou PCI (pas « System Default ») et activez « Bit-Perfect Exclusive Mode » (ou appuyez sur Ctrl+E). Le réglage est mémorisé pour chaque DAC.",
    faq_a4_2: "MyFlac négocie proprement la cession du périphérique avec PipeWire / WirePlumber via ReserveDevice1 : les échantillons arrivent intacts à 0 dB, avec changement automatique de fréquence d'échantillonnage (de 44,1 à 384 kHz, ou DSD_U32_BE natif), atténuation par le mixeur matériel du DAC lorsqu'il le permet, et restitution automatique au bureau après 10 secondes de pause.",
    faq_q5: "Comment diffuser vers un récepteur ou un amplificateur réseau UPnP / DLNA ?",
    faq_a5_1: "Vérifiez que votre PC Linux et votre lecteur ou amplificateur réseau sont sur le même réseau local. Les récepteurs UPnP / DLNA détectés apparaissent automatiquement dans le sélecteur de sortie audio de MyFlac : choisissez le vôtre pour y diffuser vos fichiers locaux et les streams Qobuz sans perte.",
    faq_a5_2: "Astuce pare-feu : les récepteurs UPnP récupèrent le flux audio auprès du serveur HTTP temporaire de MyFlac. Si le titre du morceau s'affiche sur votre lecteur mais que la lecture reste bloquée à 0:00, autorisez les connexions entrantes du réseau local dans votre pare-feu (firewalld ou ufw).",
    faq_tag_lib: "Bibliothèque",
    faq_q6: "Comment ajouter des dossiers locaux ou un NAS (SMB / NFS) et masquer les onglets de streaming inutilisés ?",
    faq_a6_1: "Ouvrez « Preferences » (Ctrl+,) → « Library » pour ajouter autant de dossiers locaux ou de partages réseau montés (SMB / CIFS ou NFS) que vous le souhaitez. Les pochettes, les paroles et la restauration de session sont chargées en arrière-plan, pour que les lecteurs réseau ne bloquent jamais l'interface.",
    faq_a6_2: "Si vous n'utilisez que votre collection locale ou certaines plateformes, allez dans « Preferences » → « General » → « Streaming Services » et désactivez Qobuz, Roon ou Spotify en un clic.",
    faq_tag_ui: "Navigation",
    faq_q7: "Comment fonctionnent le tri par année originale, les liens directs vers artistes et albums et la restauration de session ?",
    faq_a7_1: "Dans la discographie de n'importe quel artiste, vous pouvez trier par ordre croissant ou décroissant selon l'année (en privilégiant toujours la véritable année de sortie originale de l'album plutôt que celle des remasters ou rééditions), la pertinence ou le titre, tout en gardant l'en-tête de l'artiste fixé en haut.",
    faq_a7_2: "Vous pouvez aussi cliquer sur un nom d'artiste ou d'album dans la barre de lecture, l'en-tête de l'album ou le panneau d'inspection de droite pour accéder directement à tous ses albums ou morceaux, avec indicateurs de lecture orange en direct ; et en rouvrant MyFlac, vous retrouvez exactement le service, l'album et le morceau où vous vous étiez arrêté.",
    faq_q8: "Dois-je installer le Flatpak ou le paquet natif de ma distribution ?",
    faq_a8_1: "Nous recommandons le Flatpak officiel sur toutes les distributions : il inclut toutes les dépendances, est préconfiguré pour l'accès direct au DAC ALSA (/dev/snd) et à votre dossier Musique, et reçoit des mises à jour automatiques via GNOME Logiciels ou Discover.",
    faq_a8_2: "Si vous préférez l'intégration avec le gestionnaire de paquets natif, des paquets légers .rpm (Fedora / RHEL / openSUSE), .deb (Debian / Ubuntu) et .pkg.tar.zst (Arch / Manjaro / EndeavourOS) sont publiés à chaque version."
  },
  de: {
    fmt_roon: "(FLAC/PCM-Empfänger bis 24/192)",
    fmt_flac: "(bis 24 Bit / 384 kHz)",
    fmt_wav: "(unkomprimiertes PCM)",
    fmt_dsd: "(DSF / DFF — nativ auf geeigneten DACs)",
    fmt_qobuz: "(FLAC-Streaming bis 24/192)",
    fmt_spotify: "(Premium-Konto erforderlich · 320 kbit/s)",
    fmt_upnp: "(Netzwerk-Receiver und -Streamer)",
    dl_recommended: "Empfohlen",
    dl_any_distro: "Jede Linux-Distribution",
    dl_rpm_type: "Natives RPM-Paket",
    dl_rpm_desc: "Vollständige Systemintegration für Fedora 40/41/42+ und RPM-basierte Distributionen.",
    dl_deb_desc: "Standard-deb-Paket mit Abhängigkeitsauflösung über apt.",
    dl_arch_desc: "Optimiertes Binärpaket mit zstandard-Kompression für pacman.",
    dl_rpm_btn: ".rpm herunterladen (905 KB)",
    dl_deb_btn: ".deb herunterladen (333 KB)",
    dl_arch_btn: ".pkg.tar.zst herunterladen (408 KB)",
    footer_tagline: "— Konzept, Design und Leitung: Miguel Ángel Esteban",
    footer_ai_note: "Code vollständig mit KI erstellt, mit Antigravity (Google DeepMind).",
    footer_kofi: "☕ Spendier mir einen Kaffee (Ko-fi)",
    meta_description: "MyFlac ist ein kostenloser Audiophilen-Musikplayer für Linux und GNOME: Bit-Perfect-Wiedergabe, Integration von Roon Server und Roon Bridge, offizielles Qobuz-Hi-Res- und natives Spotify-Streaming, UPnP-/DLNA-Netzwerkstreaming, natives DSD und synchronisierte Songtexte.",
    btn_install: "MyFlac v0.4.0 installieren",
    btn_install_sub: "Flatpak · automatische Updates",
    btn_other_packages: "RPM · DEB · Arch Linux",
    install_hint: "Öffnet sich in GNOME Software oder Discover. Oder im Terminal:",
    copy_btn: "Kopieren",
    dl_flatpak_desc: "Isoliert und sicher, mit automatischen Updates über GNOME Software oder Discover.",
    dl_flatpak_install: "Mit automatischen Updates installieren",
    dl_flatpak_bundle: "oder das .flatpak-Paket herunterladen (12,0 MB)",
    page_title: "MyFlac — Bit-Perfect-Hi-Res-Musikplayer für Linux",
    meta_desc: "Nativer GTK4/Libadwaita-Audiophilen-Player mit Bit-Perfect-Ausgabe, integriertem Roon Server und Roon Bridge, offiziellem Qobuz-Hi-Res- und Spotify-Streaming, UPnP-/DLNA-Wiedergabe, nativem DSD und synchronisierten Songtexten.",
    nav_signal: "Signalweg",
    nav_about: "Warum MyFlac",
    nav_features: "Funktionen",
    nav_screenshots: "Screenshots",
    nav_formats: "Formate",
    nav_download: "Download",
    nav_faq: "Anleitung & FAQ",
    nav_kofi: "Spendier mir einen Kaffee",
    hero_badge: "Version 0.4.0 • Roon Server & Bridge, Qobuz Hi-Res, Spotify und UPnP / DLNA",
    hero_title: "Deine lokale Musik und deine Streaming-Dienste in unverfälschter Klangtreue",
    hero_subtitle: "Ein moderner Audiophilen-Player für Linux und GNOME. Bit-Perfect-Klang direkt an deinen DAC, integrierte Roon-Server-Steuerung und verlustfreier Roon-Bridge-Empfänger, Qobuz-Hi-Res- und Spotify-Streaming, UPnP-/DLNA-Wiedergabe, synchronisierte Songtexte sowie Infos aus Wikipedia und Discogs.",
    telemetry_upnp: "Netzwerk-Streamer",
    btn_download: "Für Linux herunterladen",
    btn_github: "Auf GitHub ansehen",
    zoom_hint: "Screenshot anklicken, um ihn in hoher Auflösung zu vergrößern",
    signal_eyebrow: "Audio-Architektur",
    signal_title: "Ein transparenter, quellenbewusster Signalweg von Anfang bis Ende",
    signal_subtitle: "Jedes verlustfreie Sample erreicht deinen DAC oder UPnP-/DLNA-Streamer unverändert. Verlustbehaftete Quellen wie Spotify passen das Ausgabe-Routing automatisch an und stellen danach nahtlos deinen exklusiven DAC wieder her.",
    sig_node1_title: "Lokale Bibliothek, Roon, Qobuz Hi-Res und Spotify",
    sig_node1_desc: "Lokale oder Netzwerkdateien (SMB / NFS) in FLAC, WAV, AIFF, ALAC und DSD, Roon-Core-Server mit verlustfreiem Roon-Bridge-Empfänger, offizielles Qobuz Studio Master bis 24/192 und native Spotify-Navigation.",
    sig_node2_title: "Bit-Perfect-Engine und quellenbewusstes Routing",
    sig_node2_desc: "Saubere D-Bus-Aushandlung mit PipeWire / WirePlumber. Kein Resampling und kein Dither bei verlustfreien Quellen, mit automatischem Kontextwechsel bei Spotify.",
    sig_node3_title: "Exklusiver ALSA-DAC oder UPnP / DLNA",
    sig_node3_desc: "Direkte Hardware-Ausgabe an deinen DAC mit integrierter Hardware-Lautstärkeregelung oder verlustfreies Netzwerkstreaming an jeden UPnP-/DLNA-Streamer, Receiver oder Verstärker.",
    about_eyebrow: "Technik & Design",
    about_title: "Warum MyFlac",
    about_subtitle: "Gemacht für alle, die bewusstes Hören lieben, jedes Instrument genießen und sich ein visuelles Erlebnis wünschen, das ihrer Audio-Anlage gerecht wird.",
    card_tag_roon: "Neu · v0.4.0",
    card_tag_new: "Highlight · Qobuz Studio Hi-Res",
    card_tag_spotify: "Spotify Premium",
    card_tag_upnp: "Netzwerk-Audio",
    feat_roon_title: "Roon Server und Bit-Perfect-Roon-Bridge-Empfänger",
    feat_roon_desc: "Mach deinen Linux-Desktop zugleich zum nativen Roon-Core-Controller und zum verlustfreien Roon-Bridge-Audioempfänger, ganz ohne externe Dienste. Automatische SOOD-Erkennung im LAN, FLAC und PCM bis 24 Bit / 192 kHz direkt an deinen exklusiven ALSA-DAC, einheitliche globale Suche (lokale Bibliothek plus verknüpftes Qobuz / TIDAL), Playlists und Live Radio.",
    feat_nav_title: "Originales Erscheinungsjahr und direkte Navigation",
    feat_nav_desc: "Sortiere jede Künstler-Diskografie auf- oder absteigend nach dem tatsächlichen ursprünglichen Erscheinungsjahr (Remaster-Daten werden ignoriert), nach Relevanz oder Titel, mit fixierten Überschriften. Klicke auf einen Künstler- oder Albumnamen, um direkt zu dessen Ansicht zu springen, und öffne MyFlac genau beim zuletzt aktiven Dienst, Album und Titel wieder.",
    feat_qobuz_title: "Offizielles Qobuz-Hi-Res-Streaming",
    feat_qobuz_desc: "Durchsuche und streame Millionen Studio-Master-Alben in FLAC bis 24 Bit / 192 kHz direkt in MyFlac. Genrefilter, redaktionelle Neuerscheinungen und persönliche Favoriten, mit Web-Anmeldung per Klick.",
    feat_spotify_title: "Nativ integriertes Spotify",
    feat_spotify_desc: "Verbinde dein Spotify-Premium-Konto mit einem Klick per OAuth im Browser und entdecke Neuerscheinungen, empfohlene Playlists, deine eigenen Playlists und vollständige Künstler-Diskografien mit synchronisierten Songtexten und Lexikon-Karten. Erfordert ein kostenpflichtiges Spotify-Premium-Abo. Bit-Perfect und UPnP werden bei Spotify automatisch pausiert und dein DAC danach wiederhergestellt.",
    feat_upnp_title: "UPnP-/DLNA-Netzwerkstreaming",
    feat_upnp_desc: "Streame deine lokale Musikbibliothek und verlustfreie Streaming-Wiedergabe an jeden UPnP-/DLNA-kompatiblen Netzwerk-Receiver, Streamer oder Verstärker in verlustfreier Hi-Res-Qualität, mit Live-Steuerung und Metadaten in Echtzeit.",
    feat_bitperfect_title: "Reines Bit-Perfect-Audio und natives DSD",
    feat_bitperfect_desc: "Direkte Hardware-Ausgabe an deinen DAC über exklusives ALSA, abgestimmt mit PipeWire, sodass das System das Gerät nie verliert. Kein Resampling, kein Dither, natives DSD auf geeigneten DACs und Lautstärke direkt im DAC. Die Ausgabeauswahl zeigt immer, was tatsächlich beim DAC ankommt.",
    feat_lyrics_title: "Synchronisierte Songtexte im Roon-Stil",
    feat_lyrics_desc: "Automatische Songtexte in Echtzeit (LRC) für deine lokale Bibliothek, Roon, Qobuz und Spotify. Die aktive Zeile scrollt sanft in der Bildschirmmitte, vergangene Zeilen werden blasser, und ein Klick auf eine Zeile springt sofort zu genau dieser Sekunde.",
    feat_backdrop_title: "Libadwaita-Design und zehn Farbtöne",
    feat_backdrop_desc: "Klare, flache Wiedergabesteuerung, nativ in GNOME integriert, und zehn augenschonende Farbtöne: standardmäßig Warm Paper und Obsidian, dazu Slate, Graphite, Sage, Midnight, Espresso oder OLED, optional mit unscharfem Künstlerhintergrund.",
    feat_info_title: "Infos aus Wikipedia und Discogs",
    feat_info_desc: "Integrierte Tabs mit der Geschichte hinter Song, Album und Künstler: Erscheinungsjahr, Label, Credits von Musikern und Produzenten sowie Liner Notes, automatisch in deine Sprache übersetzt.",
    feat_views_title: "Drei Ansichten für jeden Moment",
    feat_views_desc: "Zweispaltiger Browser zum Entdecken deiner Musik, schwebender Mini-Player mit 500×500 px für konzentriertes Arbeiten oder der Vollbild-Super-Player mit Phosphor-Oszilloskop.",
    feat_tray_title: "Steuerung über den Infobereich",
    feat_tray_desc: "Ein Linksklick öffnet ein elegantes Popup mit Cover und Fortschrittsbalken, ein Rechtsklick ein vollständiges D-Bus-Menü, und mit dem Mausrad änderst du sofort die Lautstärke.",
    gallery_title: "Screenshot-Galerie",
    gallery_subtitle: "Entdecke die verschiedenen Ansichten und Anzeigemodi von MyFlac.",
    tab_main: "Hauptfenster",
    tab_super: "Super-Player",
    tab_mini: "Mini-Player",
    cap_main: "Hauptfenster: Spaltenbrowser (Künstler / Alben), unscharfer Stimmungshintergrund, Wiedergabeleiste und Inspektor mit Infokarten und audiophilen Audiodaten.",
    cap_super: "Vollbild-Super-Player: dynamische, hochauflösende Künstlerfotos, durchscheinendes Panel mit synchronisierten Songtexten und schwebende Wiedergabesteuerung.",
    cap_mini: "Schwebender Mini-Player (500×500 px): schlichtes Albumcover oder interaktives Oszilloskop mit Bedienelementen, die beim Überfahren mit der Maus erscheinen und sich sonst ausblenden.",
    formats_eyebrow: "Studio-Standards",
    formats_title: "Unterstützung vieler Formate",
    formats_subtitle: "Spielt alltägliche Audioformate, integrierte Streaming-Dienste und anspruchsvolle Hi-Res-Studio-Master-Standards nahtlos ab.",
    dl_title: "Download & Installation",
    dl_subtitle: "Wähle das passende Paket für deine GNU/Linux-Distribution.",
    copied_text: "Kopiert!",
    copy_text: "Kopieren",
    faq_eyebrow: "Einrichtung & Hilfe",
    faq_title: "Anleitung zur Einrichtung der Dienste & FAQ",
    faq_subtitle: "Schritt-für-Schritt-Anleitungen zur Einrichtung von Roon, Qobuz Hi-Res, Spotify, Bit-Perfect-DAC-Ausgabe und UPnP-/DLNA-Netzwerkstreaming.",
    faq_q1: "Wie richte ich Roon Server und den Bit-Perfect-Roon-Bridge-Empfänger in MyFlac ein?",
    faq_a1_1: "1. Mit dem Roon Core verbinden: Öffne in MyFlac den Tab Roon und klicke auf „Configure Roon“. MyFlac findet deinen Server automatisch im LAN (SOOD UDP 9003), oder du gibst IP-Adresse und Port ein (standardmäßig 9330).",
    faq_a1_2: "2. Erweiterung autorisieren: Öffne in der offiziellen Roon-App Einstellungen → Erweiterungen und klicke neben „MyFlac Hi-Res Player“ auf Aktivieren (Enable).",
    faq_a1_3: "3. Die Audiozone „MyFlac“ aktivieren: Gehe in Roon zu Einstellungen → Setup und schalte „Enable Squeezebox Support“ ein. Öffne dann Einstellungen → Audio, suche „MyFlac“ unter Squeezebox und klicke auf Aktivieren. MyFlac streamt nun deine Roon-Bibliothek, verknüpfte Qobuz- oder TIDAL-Konten und Live Radio verlustfrei in FLAC/PCM bis 24 Bit / 192 kHz direkt an deinen Bit-Perfect-DAC, mit Oszilloskop, Songtexten und Lexikon-Karten.",
    faq_q2: "Wie melde ich mich an und streame Qobuz Hi-Res?",
    faq_a2_1: "MyFlac bringt Qobuz-Unterstützung mit, ohne dass du Entwicklerschlüssel einrichten musst. Öffne den Tab Qobuz und klicke auf „Sign in“, mit E-Mail und Passwort oder über das eingebettete Web-Anmeldefenster.",
    faq_a2_2: "Im Flatpak ist alles bereits enthalten; bei nativen Paketen (RPM, DEB, Arch) installiere webkitgtk-6.0 (gir1.2-webkit-6.0), wenn du dich über Google oder Apple anmeldest. Die Wiedergabe streamt Studio-Master-FLAC bis 24 Bit / 192 kHz sowohl an exklusive ALSA-DACs als auch an UPnP-/DLNA-Streamer.",
    faq_q3: "Was brauche ich für das integrierte Spotify, und wie verhält es sich zu Bit-Perfect?",
    faq_a3_1: "Ein aktives Spotify-Premium-Abo ist erforderlich. Öffne den Tab Spotify und klicke auf „Sign in“, um dein Konto mit einem Klick per OAuth 2.0 PKCE im Browser zu autorisieren. Das Flatpak enthält alles; bei nativen Paketen muss yt-dlp installiert sein.",
    faq_a3_2: "Während der Spotify-Wiedergabe (320 kbit/s) pausiert MyFlac automatisch den exklusiven Bit-Perfect-Modus und die UPnP-/DLNA-Ausgaben, damit der Ton sauber über den Systemmixer läuft, ohne deine gespeicherten Einstellungen zu ändern. Sobald du zur lokalen Bibliothek, zu Roon oder Qobuz zurückkehrst, wird dein exklusiver DAC oder Netzwerk-Streamer wiederhergestellt.",
    faq_q4: "Wie aktiviere ich den exklusiven Bit-Perfect-Modus, die Hardware-Lautstärke des DACs und natives DSD?",
    faq_a4_1: "Klicke auf das Lautsprechersymbol in der Wiedergabeleiste, wähle deinen USB- oder PCI-DAC (nicht „System Default“) und aktiviere „Bit-Perfect Exclusive Mode“ (oder drücke Strg+E). Die Einstellung wird pro DAC gespeichert.",
    faq_a4_2: "MyFlac handelt die Geräteübergabe mit PipeWire / WirePlumber sauber über ReserveDevice1 aus: Die Samples kommen unverändert bei 0 dB an, mit automatischem Wechsel der Abtastrate (44,1 bis 384 kHz oder natives DSD_U32_BE), Dämpfung über den Hardware-Mixer im DAC, sofern unterstützt, und automatischer Freigabe an den Desktop nach 10 Sekunden Pause.",
    faq_q5: "Wie streame ich an einen UPnP-/DLNA-Netzwerk-Receiver oder -Verstärker?",
    faq_a5_1: "Stelle sicher, dass dein Linux-PC und dein Netzwerk-Streamer oder Verstärker im selben LAN sind. Gefundene UPnP-/DLNA-Renderer erscheinen automatisch in der Audioausgabe-Auswahl von MyFlac – wähle deinen aus, um lokale Dateien und verlustfreie Qobuz-Streams abzuspielen.",
    faq_a5_2: "Firewall-Tipp: UPnP-Renderer holen den Audiostream vom temporären HTTP-Server von MyFlac ab. Wenn der Titel auf dem Display deines Streamers erscheint, die Wiedergabe aber bei 0:00 bleibt, erlaube eingehende LAN-Verbindungen in deiner Firewall (firewalld oder ufw).",
    faq_tag_lib: "Bibliothek",
    faq_q6: "Wie füge ich lokale Ordner oder ein NAS (SMB / NFS) hinzu und blende ungenutzte Streaming-Tabs aus?",
    faq_a6_1: "Öffne „Preferences“ (Strg+,) → „Library“, um beliebig viele lokale Ordner oder eingebundene Netzwerkfreigaben (SMB / CIFS oder NFS) hinzuzufügen. Cover, Songtexte und Sitzungswiederherstellung werden im Hintergrund geladen, damit Netzlaufwerke die Oberfläche nie einfrieren.",
    faq_a6_2: "Wenn du nur deine lokale Sammlung oder bestimmte Dienste nutzt, gehe zu „Preferences“ → „General“ → „Streaming Services“ und schalte Qobuz, Roon oder Spotify mit einem Klick aus.",
    faq_tag_ui: "Navigation",
    faq_q7: "Wie funktionieren die Sortierung nach Originaljahr, die direkten Künstler- und Album-Links und die Sitzungswiederherstellung?",
    faq_a7_1: "In der Diskografie jedes Künstlers kannst du auf- oder absteigend nach Jahr sortieren (wobei immer das tatsächliche ursprüngliche Erscheinungsjahr des Albums Vorrang vor Remaster- oder Neuauflagen-Daten hat), nach Relevanz oder Titel, während die Künstler-Überschrift oben fixiert bleibt.",
    faq_a7_2: "Außerdem kannst du in der Wiedergabeleiste, im Albumkopf oder im Inspektor rechts auf einen Künstler- oder Albumnamen klicken, um direkt zu allen Alben oder Titeln zu springen, mit orangefarbenen Live-Wiedergabeanzeigen – und beim erneuten Öffnen stellt MyFlac automatisch genau den Dienst, das Album und den Titel wieder her, bei dem du aufgehört hast.",
    faq_q8: "Soll ich das Flatpak oder das native Paket meiner Distribution installieren?",
    faq_a8_1: "Wir empfehlen das offizielle Flatpak auf jeder Distribution: Es enthält alle Abhängigkeiten, ist für den direkten Zugriff auf ALSA-DACs (/dev/snd) und deinen Musikordner vorkonfiguriert und erhält automatische Updates über GNOME Software oder Discover.",
    faq_a8_2: "Wenn du die Integration in den nativen Paketmanager bevorzugst, gibt es mit jeder Version schlanke Pakete als .rpm (Fedora / RHEL / openSUSE), .deb (Debian / Ubuntu) und .pkg.tar.zst (Arch / Manjaro / EndeavourOS)."
  },
  nl: {
    fmt_roon: "(FLAC/PCM-ontvanger tot 24/192)",
    fmt_flac: "(tot 24-bit / 384 kHz)",
    fmt_wav: "(ongecomprimeerde PCM)",
    fmt_dsd: "(DSF / DFF — native op geschikte DAC's)",
    fmt_qobuz: "(FLAC-streaming tot 24/192)",
    fmt_spotify: "(Premium-account vereist · 320 kbit/s)",
    fmt_upnp: "(netwerkontvangers en -streamers)",
    dl_recommended: "Aanbevolen",
    dl_any_distro: "Elke Linux-distributie",
    dl_rpm_type: "Native RPM-pakket",
    dl_rpm_desc: "Volledige systeemintegratie voor Fedora 40/41/42+ en op RPM gebaseerde distributies.",
    dl_deb_desc: "Standaard deb-pakket met afhankelijkheden die via apt worden opgelost.",
    dl_arch_desc: "Geoptimaliseerd binair pakket met zstandard-compressie voor pacman.",
    dl_rpm_btn: ".rpm downloaden (905 KB)",
    dl_deb_btn: ".deb downloaden (333 KB)",
    dl_arch_btn: ".pkg.tar.zst downloaden (408 KB)",
    footer_tagline: "— Concept, ontwerp en regie: Miguel Ángel Esteban",
    footer_ai_note: "Code volledig met AI gegenereerd met Antigravity (Google DeepMind).",
    footer_kofi: "☕ Trakteer me op een koffie (Ko-fi)",
    meta_description: "MyFlac is een gratis audiofiele muziekspeler voor Linux en GNOME: bit-perfect afspelen, integratie met Roon Server en Roon Bridge, officiële Qobuz Hi-Res- en native Spotify-streaming, UPnP-/DLNA-netwerkstreaming, native DSD en gesynchroniseerde songteksten.",
    btn_install: "MyFlac v0.4.0 installeren",
    btn_install_sub: "Flatpak · automatische updates",
    btn_other_packages: "RPM · DEB · Arch Linux",
    install_hint: "Opent in GNOME Software of Discover. Of via de terminal:",
    copy_btn: "Kopiëren",
    dl_flatpak_desc: "Afgeschermd en veilig, met automatische updates via GNOME Software of Discover.",
    dl_flatpak_install: "Installeren met automatische updates",
    dl_flatpak_bundle: "of download het .flatpak-pakket (12,0 MB)",
    page_title: "MyFlac — Bit-perfect Hi-Res-muziekspeler voor Linux",
    meta_desc: "Native GTK4/Libadwaita audiofiele muziekspeler met bit-perfect uitvoer, geïntegreerde Roon Server en Roon Bridge, officiële Qobuz Hi-Res- en Spotify-streaming, UPnP-/DLNA-casting, native DSD en gesynchroniseerde songteksten.",
    nav_signal: "Signaalpad",
    nav_about: "Waarom MyFlac",
    nav_features: "Functies",
    nav_screenshots: "Screenshots",
    nav_formats: "Formaten",
    nav_download: "Downloaden",
    nav_faq: "Handleiding & FAQ",
    nav_kofi: "Trakteer me op een koffie",
    hero_badge: "Versie 0.4.0 • Roon Server & Bridge, Qobuz Hi-Res, Spotify en UPnP / DLNA",
    hero_title: "Je lokale muziek en streamingdiensten in ongerepte geluidskwaliteit",
    hero_subtitle: "Een moderne audiofiele speler voor Linux en GNOME. Bit-perfect geluid rechtstreeks naar je DAC, geïntegreerde bediening van Roon Server en een lossless Roon Bridge-ontvanger, Qobuz Hi-Res- en Spotify-streaming, UPnP-/DLNA-casting, gesynchroniseerde songteksten en achtergrondinformatie uit Wikipedia en Discogs.",
    telemetry_upnp: "Netwerkstreamers",
    btn_download: "Downloaden voor Linux",
    btn_github: "Bekijken op GitHub",
    zoom_hint: "Klik op de screenshot om hem in hoge resolutie te vergroten",
    signal_eyebrow: "Audio-architectuur",
    signal_title: "Een transparant signaalpad dat zich van begin tot eind aan de bron aanpast",
    signal_subtitle: "Elke lossless sample komt onaangetast aan bij je DAC of UPnP-/DLNA-streamer, terwijl lossy bronnen zoals Spotify de uitvoer automatisch aanpassen en daarna naadloos je exclusieve DAC herstellen.",
    sig_node1_title: "Lokale bibliotheek, Roon, Qobuz Hi-Res en Spotify",
    sig_node1_desc: "Lokale of netwerkbestanden (SMB / NFS) in FLAC, WAV, AIFF, ALAC en DSD, Roon Core-server met lossless Roon Bridge-ontvanger, officiële Qobuz Studio Master tot 24/192 en native browsen door Spotify.",
    sig_node2_title: "Bit-perfect engine en routering per bron",
    sig_node2_desc: "Nette D-Bus-afstemming met PipeWire / WirePlumber. Geen resampling of dither bij lossless bronnen, met automatische contextwissel wanneer je Spotify gebruikt.",
    sig_node3_title: "Exclusieve ALSA-DAC of UPnP / DLNA",
    sig_node3_desc: "Directe hardware-uitvoer naar je DAC met geïntegreerde hardwarevolumeregeling, of lossless netwerkstreaming naar elke UPnP-/DLNA-streamer, -ontvanger of -versterker.",
    about_eyebrow: "Techniek & ontwerp",
    about_title: "Waarom MyFlac",
    about_subtitle: "Gemaakt voor wie houdt van aandachtig luisteren, van elk instrument geniet en een visuele ervaring wil die recht doet aan de eigen audioapparatuur.",
    card_tag_roon: "Nieuw · v0.4.0",
    card_tag_new: "Uitgelicht · Qobuz Studio Hi-Res",
    card_tag_spotify: "Spotify Premium",
    card_tag_upnp: "Netwerkaudio",
    feat_roon_title: "Roon Server en bit-perfect Roon Bridge-ontvanger",
    feat_roon_desc: "Maak van je Linux-desktop zowel een native Roon Core-controller als een lossless Roon Bridge-audio-ontvanger, zonder externe daemons. Automatische SOOD-detectie in het lokale netwerk, FLAC en PCM tot 24-bit / 192 kHz rechtstreeks naar je exclusieve ALSA-DAC, één globale zoekfunctie (lokale bibliotheek plus gekoppelde Qobuz / TIDAL), afspeellijsten en Live Radio.",
    feat_nav_title: "Oorspronkelijk releasejaar en directe navigatie",
    feat_nav_desc: "Sorteer de discografie van elke artiest oplopend of aflopend op het echte oorspronkelijke releasejaar (remasterdata worden genegeerd), relevantie of titel, met vaste koppen. Klik op een artiest- of albumnaam om direct naar de bijbehorende weergave te gaan, en open MyFlac opnieuw precies bij de laatst actieve dienst, het album en het nummer.",
    feat_qobuz_title: "Officiële Qobuz Hi-Res-streaming",
    feat_qobuz_desc: "Blader door en stream miljoenen studiomaster-albums in FLAC tot 24-bit / 192 kHz, direct in MyFlac. Genrefilters, redactionele releases en persoonlijke favorieten, met inloggen via het web in één klik.",
    feat_spotify_title: "Native geïntegreerde Spotify",
    feat_spotify_desc: "Koppel je Spotify Premium-account met één klik via OAuth in de browser en ontdek nieuwe releases, uitgelichte afspeellijsten, je eigen afspeellijsten en volledige discografieën van artiesten, met gesynchroniseerde songteksten en encyclopediekaarten. Vereist een betaald Spotify Premium-abonnement. Bit-perfect en UPnP worden bij Spotify automatisch gepauzeerd en je DAC wordt daarna hersteld.",
    feat_upnp_title: "UPnP-/DLNA-netwerkstreaming",
    feat_upnp_desc: "Stream zowel je lokale muziekbibliotheek als lossless streaming naar elke UPnP-/DLNA-compatibele netwerkontvanger, -streamer of -versterker in lossless Hi-Res-kwaliteit, met live bediening en metadata in realtime.",
    feat_bitperfect_title: "Zuivere bit-perfect audio en native DSD",
    feat_bitperfect_desc: "Directe hardware-uitvoer naar je DAC via exclusieve ALSA, afgestemd met PipeWire zodat het systeem het apparaat nooit kwijtraakt. Geen resampling of dither, native DSD op geschikte DAC's en volume dat de DAC zelf regelt. De uitvoerkiezer laat altijd zien wat er echt aankomt.",
    feat_lyrics_title: "Gesynchroniseerde songteksten in Roon-stijl",
    feat_lyrics_desc: "Automatische songteksten in realtime (LRC) voor je lokale bibliotheek, Roon, Qobuz en Spotify. De actieve regel scrolt soepel in het midden van het scherm, eerdere regels vervagen, en een klik op een regel springt meteen naar precies die seconde.",
    feat_backdrop_title: "Libadwaita-ontwerp en tien themakleuren",
    feat_backdrop_desc: "Strakke, vlakke afspeelknoppen die native in GNOME passen, en tien rustgevende tinten: standaard Warm Paper en Obsidian, plus Slate, Graphite, Sage, Midnight, Espresso of OLED, optioneel met een vervaagde artiestenachtergrond.",
    feat_info_title: "Informatie uit Wikipedia en Discogs",
    feat_info_desc: "Geïntegreerde tabbladen over het verhaal achter het nummer, het album en de artiest: releasejaar, label, credits van muzikanten en producers, en hoesteksten, automatisch vertaald naar jouw taal.",
    feat_views_title: "Drie weergaven voor elk moment",
    feat_views_desc: "Browser met twee kolommen om je muziek te verkennen, een zwevende Mini-Player van 500×500 px om geconcentreerd te werken, of de Super-Player op volledig scherm met fosforoscilloscoop.",
    feat_tray_title: "Bediening vanuit het systeemvak",
    feat_tray_desc: "Met de linkermuisknop open je een strak pop-upvenster met hoes en voortgangsbalk, met de rechtermuisknop een volledig D-Bus-menu, en met het scrollwiel regel je direct het volume.",
    gallery_title: "Screenshotgalerij",
    gallery_subtitle: "Bekijk de verschillende weergaven en weergavemodi van MyFlac.",
    tab_main: "Hoofdvenster",
    tab_super: "Super-Player",
    tab_mini: "Mini-Player",
    cap_main: "Hoofdvenster: kolombrowser (Artiesten / Albums), vervaagde sfeerachtergrond, afspeelbalk en inspectiepaneel met infokaarten en audiofiele audiogegevens.",
    cap_super: "Super-Player op volledig scherm: dynamische artiestfoto's in hoge resolutie, doorschijnend paneel met gesynchroniseerde songteksten en zwevende afspeelknoppen.",
    cap_mini: "Zwevende Mini-Player (500×500 px): strakke albumhoes of interactieve oscilloscoop, met knoppen die verschijnen wanneer je er met de muis overheen gaat en zich daarna weer verbergen.",
    formats_eyebrow: "Studiostandaarden",
    formats_title: "Ondersteuning voor veel formaten",
    formats_subtitle: "Speelt moeiteloos alledaagse audioformaten, geïntegreerde streamingdiensten en veeleisende Hi-Res-studiomasterstandaarden af.",
    dl_title: "Downloaden & installeren",
    dl_subtitle: "Kies het pakket dat bij jouw GNU/Linux-distributie past.",
    copied_text: "Gekopieerd!",
    copy_text: "Kopiëren",
    faq_eyebrow: "Instellen & hulp",
    faq_title: "Handleiding voor het instellen van diensten & FAQ",
    faq_subtitle: "Stapsgewijze instructies om Roon, Qobuz Hi-Res, Spotify, bit-perfect DAC-uitvoer en UPnP-/DLNA-netwerkstreaming in te stellen.",
    faq_q1: "Hoe stel ik Roon Server en de bit-perfect Roon Bridge-ontvanger in MyFlac in?",
    faq_a1_1: "1. Maak verbinding met je Roon Core: open in MyFlac het tabblad Roon en klik op ‘Configure Roon’. MyFlac vindt je server automatisch in het lokale netwerk (SOOD UDP 9003), of je voert het IP-adres en de poort in (standaard 9330).",
    faq_a1_2: "2. Geef de extensie toestemming: open in de officiële Roon-app Instellingen → Extensies en klik op Inschakelen (Enable) naast ‘MyFlac Hi-Res Player’.",
    faq_a1_3: "3. Schakel de audiozone ‘MyFlac’ in: ga in Roon naar Instellingen → Setup en zet ‘Enable Squeezebox Support’ aan. Open daarna Instellingen → Audio, zoek ‘MyFlac’ onder Squeezebox en klik op Inschakelen. MyFlac streamt nu je Roon-bibliotheek, gekoppelde Qobuz- of TIDAL-accounts en Live Radio lossless in FLAC/PCM tot 24-bit / 192 kHz rechtstreeks naar je bit-perfect DAC, met oscilloscoop, songteksten en encyclopediekaarten.",
    faq_q2: "Hoe log ik in en stream ik Qobuz Hi-Res?",
    faq_a2_1: "MyFlac heeft ingebouwde Qobuz-ondersteuning zonder ontwikkelaarssleutels die je zelf moet instellen. Open het tabblad Qobuz en klik op ‘Sign in’ met je e-mailadres en wachtwoord of via het ingebouwde webinlogvenster.",
    faq_a2_2: "In de Flatpak zit alles al inbegrepen; bij native pakketten (RPM, DEB, Arch) installeer je webkitgtk-6.0 (gir1.2-webkit-6.0) als je via Google of Apple inlogt. Het afspelen streamt Studio Master-FLAC tot 24-bit / 192 kHz naar zowel exclusieve ALSA-DAC's als UPnP-/DLNA-streamers.",
    faq_q3: "Wat heb ik nodig voor de geïntegreerde Spotify, en hoe gaat dat samen met bit-perfect?",
    faq_a3_1: "Een actief Spotify Premium-abonnement is vereist. Open het tabblad Spotify en klik op ‘Sign in’ om je account met één klik te autoriseren via OAuth 2.0 PKCE in je browser. De Flatpak bevat alles; bij native pakketten moet yt-dlp geïnstalleerd zijn.",
    faq_a3_2: "Tijdens het afspelen van Spotify (320 kbit/s) pauzeert MyFlac automatisch de exclusieve bit-perfect modus en de UPnP-/DLNA-uitvoer, zodat het geluid netjes via de systeemmixer loopt zonder je opgeslagen instellingen te wijzigen. Zodra je terugkeert naar je lokale bibliotheek, Roon of Qobuz, wordt je exclusieve DAC of netwerkstreamer hersteld.",
    faq_q4: "Hoe schakel ik de exclusieve bit-perfect modus, het hardwarevolume van de DAC en native DSD in?",
    faq_a4_1: "Klik op het luidsprekerpictogram in de afspeelbalk, kies je USB- of PCI-DAC (niet ‘System Default’) en schakel ‘Bit-Perfect Exclusive Mode’ in (of druk op Ctrl+E). De voorkeur wordt per DAC onthouden.",
    faq_a4_2: "MyFlac regelt de overdracht van het apparaat netjes met PipeWire / WirePlumber via ReserveDevice1: samples komen onaangetast aan op 0 dB, met automatische wisseling van samplefrequentie (44,1 tot 384 kHz of native DSD_U32_BE), demping via de hardwaremixer in de DAC als die dat ondersteunt, en automatische vrijgave aan het bureaublad na 10 seconden pauze.",
    faq_q5: "Hoe stream ik naar een UPnP-/DLNA-netwerkontvanger of -versterker?",
    faq_a5_1: "Zorg dat je Linux-pc en je netwerkstreamer of versterker in hetzelfde lokale netwerk zitten. Gevonden UPnP-/DLNA-renderers verschijnen automatisch in de audio-uitvoerkiezer van MyFlac – kies de jouwe om lokale bestanden en lossless Qobuz-streams af te spelen.",
    faq_a5_2: "Firewalltip: UPnP-renderers halen de audiostream op bij de tijdelijke HTTP-server van MyFlac. Verschijnt de titel van het nummer op het scherm van je streamer maar blijft het afspelen op 0:00 staan, sta dan inkomende verbindingen uit het lokale netwerk toe in je firewall (firewalld of ufw).",
    faq_tag_lib: "Bibliotheek",
    faq_q6: "Hoe voeg ik lokale mappen of een NAS (SMB / NFS) toe en verberg ik ongebruikte streamingtabbladen?",
    faq_a6_1: "Open ‘Preferences’ (Ctrl+,) → ‘Library’ om zoveel lokale mappen of gekoppelde netwerkshares (SMB / CIFS of NFS) toe te voegen als je wilt. Hoezen, songteksten en sessieherstel worden op de achtergrond geladen, zodat netwerkschijven de interface nooit laten vastlopen.",
    faq_a6_2: "Gebruik je alleen je lokale collectie of bepaalde diensten, ga dan naar ‘Preferences’ → ‘General’ → ‘Streaming Services’ en zet Qobuz, Roon of Spotify met één klik uit.",
    faq_tag_ui: "Navigatie",
    faq_q7: "Hoe werken sorteren op oorspronkelijk jaar, directe links naar artiesten en albums, en sessieherstel?",
    faq_a7_1: "In de discografie van elke artiest kun je oplopend of aflopend sorteren op jaar (waarbij altijd het echte oorspronkelijke releasejaar van het album voorgaat op remaster- of heruitgavedata), relevantie of titel, terwijl de kop van de artiest bovenaan vast blijft staan.",
    faq_a7_2: "Je kunt ook op een artiest- of albumnaam klikken in de afspeelbalk, de albumkop of het inspectiepaneel rechts om direct naar al hun albums of nummers te gaan, met oranje live-afspeelindicatoren – en wanneer je MyFlac opnieuw opent, wordt automatisch precies de dienst, het album en het nummer hersteld waar je gebleven was.",
    faq_q8: "Moet ik de Flatpak installeren of het native pakket van mijn distributie?",
    faq_a8_1: "We raden de officiële Flatpak aan op elke distributie: die bevat alle afhankelijkheden, is vooraf ingesteld voor directe toegang tot ALSA-DAC's (/dev/snd) en je muziekmap, en krijgt automatische updates via GNOME Software of Discover.",
    faq_a8_2: "Geef je de voorkeur aan integratie met de native pakketbeheerder, dan worden bij elke release lichte pakketten gepubliceerd als .rpm (Fedora / RHEL / openSUSE), .deb (Debian / Ubuntu) en .pkg.tar.zst (Arch / Manjaro / EndeavourOS)."
  }
};

// ==========================================
// 2. Language Engine
// ==========================================
let currentLang = "es";

function detectLanguage() {
  const pageLang = document.documentElement.getAttribute("lang");
  return translations[pageLang] ? pageLang : "es";
}

function setLanguage(lang) {
  if (!translations[lang]) lang = "es";
  currentLang = lang;
  localStorage.setItem("myflac_lang", lang);

  document.documentElement.lang = lang;

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (translations[lang][key]) {
      el.textContent = translations[lang][key];
    }
  });

  if (translations[lang].page_title) {
    document.title = translations[lang].page_title;
  }

  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-lang") === lang);
  });
}

// ==========================================
// 3. Theme Engine (Dark by default)
// ==========================================
function getEffectiveTheme() {
  const current = document.documentElement.getAttribute("data-theme");
  if (current === "dark" || current === "light") return current;
  return "dark";
}

function getSavedTheme() {
  try {
    const saved = localStorage.getItem("myflac_theme");
    return saved === "light" || saved === "dark" ? saved : null;
  } catch (e) {
    return null;
  }
}

// Oscuro por defecto; solo se guarda el tema cuando el usuario lo cambia con el botón
function initTheme() {
  applyTheme(getSavedTheme() || "dark");
}

function applyTheme(theme, persist = false) {
  const effective = theme === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", effective);
  if (persist) {
    try { localStorage.setItem("myflac_theme", effective); } catch (e) {}
  }
  applyThemedScreenshots(effective);
}

function applyThemedScreenshots(theme) {
  document.querySelectorAll("img[data-src-dark][data-src-light]").forEach((img) => {
    const src = img.getAttribute(theme === "light" ? "data-src-light" : "data-src-dark");
    if (img.getAttribute("src") !== src) {
      img.setAttribute("src", src);
    }
  });
  const modalImg = document.getElementById("lightboxImage");
  const modal = document.getElementById("lightboxModal");
  if (modalImg && modal && modal.classList.contains("active")) {
    const current = document.querySelector(`img[data-src-dark="${modalImg.dataset.darkSrc || ""}"]`);
    if (current) modalImg.src = current.src;
  }
}

function toggleTheme() {
  const effective = getEffectiveTheme();
  const next = effective === "dark" ? "light" : "dark";
  applyTheme(next, true);
}

// ==========================================
// 4. Hero Interactive Carousel & Tabs Engine
// ==========================================
function prefersReducedMotion() {
  return Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
}

let currentSlideIndex = 0;
let carouselAutoplayTimer = null;
let isLightboxActive = false;

const slideCaptions = ["cap_main", "cap_super", "cap_mini"];

function initCarousel() {
  const container = document.getElementById("carouselContainer");
  const track = document.getElementById("carouselTrack");
  const prevBtn = document.getElementById("carouselPrev");
  const nextBtn = document.getElementById("carouselNext");
  const dots = document.querySelectorAll("#carouselIndicators .indicator-dot");
  const tabs = document.querySelectorAll("#showcaseTabs .showcase-tab");
  const captionEl = document.getElementById("carouselCaption");
  const slides = document.querySelectorAll(".carousel-slide");
  const totalSlides = slides.length;

  if (!container || !track || totalSlides === 0) return;

  function updateSlide(index, userInitiated = false) {
    if (index < 0) {
      currentSlideIndex = totalSlides - 1;
    } else if (index >= totalSlides) {
      currentSlideIndex = 0;
    } else {
      currentSlideIndex = index;
    }

    track.style.transform = `translateX(-${currentSlideIndex * 100}%)`;

    slides.forEach((slide, idx) => {
      slide.classList.toggle("active", idx === currentSlideIndex);
    });

    dots.forEach((dot, idx) => {
      dot.classList.toggle("active", idx === currentSlideIndex);
    });

    tabs.forEach((tab, idx) => {
      const isAct = idx === currentSlideIndex;
      tab.classList.toggle("active", isAct);
      tab.setAttribute("aria-selected", isAct ? "true" : "false");
    });

    if (captionEl) {
      const capKey = slideCaptions[currentSlideIndex] || "cap_main";
      captionEl.setAttribute("data-i18n", capKey);
      captionEl.style.opacity = "0";
      setTimeout(() => {
        captionEl.textContent = (translations[currentLang] && translations[currentLang][capKey]) || "";
        captionEl.style.opacity = "1";
      }, 150);
    }

    if (userInitiated) {
      resetAutoplay();
    }
  }

  function startAutoplay() {
    stopAutoplay();
    if (!isLightboxActive && !prefersReducedMotion()) {
      carouselAutoplayTimer = setInterval(() => {
        updateSlide(currentSlideIndex + 1, false);
      }, 4500);
    }
  }

  function stopAutoplay() {
    if (carouselAutoplayTimer) {
      clearInterval(carouselAutoplayTimer);
      carouselAutoplayTimer = null;
    }
  }

  function resetAutoplay() {
    stopAutoplay();
    startAutoplay();
  }

  if (prevBtn) {
    prevBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      updateSlide(currentSlideIndex - 1, true);
    });
  }

  if (nextBtn) {
    nextBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      updateSlide(currentSlideIndex + 1, true);
    });
  }

  dots.forEach((dot) => {
    dot.addEventListener("click", (e) => {
      e.stopPropagation();
      const targetIndex = parseInt(dot.getAttribute("data-slide"), 10);
      if (!isNaN(targetIndex)) {
        updateSlide(targetIndex, true);
      }
    });
  });

  tabs.forEach((tab) => {
    tab.addEventListener("click", (e) => {
      e.stopPropagation();
      const targetIndex = parseInt(tab.getAttribute("data-slide"), 10);
      if (!isNaN(targetIndex)) {
        updateSlide(targetIndex, true);
      }
    });
  });

  container.addEventListener("mouseenter", () => {
    stopAutoplay();
  });

  container.addEventListener("mouseleave", () => {
    if (!isLightboxActive) {
      startAutoplay();
    }
  });

  let touchStartX = 0;
  let touchStartY = 0;

  container.addEventListener(
    "touchstart",
    (e) => {
      touchStartX = e.changedTouches[0].screenX;
      touchStartY = e.changedTouches[0].screenY;
      stopAutoplay();
    },
    { passive: true }
  );

  container.addEventListener(
    "touchend",
    (e) => {
      const diffX = e.changedTouches[0].screenX - touchStartX;
      const diffY = e.changedTouches[0].screenY - touchStartY;
      if (Math.abs(diffX) > Math.abs(diffY) && Math.abs(diffX) > 40) {
        if (diffX < 0) {
          updateSlide(currentSlideIndex + 1, true);
        } else {
          updateSlide(currentSlideIndex - 1, true);
        }
      }
      if (!isLightboxActive) {
        startAutoplay();
      }
    },
    { passive: true }
  );

  window.addEventListener("keydown", (e) => {
    if (isLightboxActive) return;
    if (document.activeElement && (document.activeElement.tagName === "INPUT" || document.activeElement.tagName === "TEXTAREA")) return;
    if (e.key === "ArrowLeft") {
      updateSlide(currentSlideIndex - 1, true);
    } else if (e.key === "ArrowRight") {
      updateSlide(currentSlideIndex + 1, true);
    }
  });

  window.pauseCarouselAutoplay = stopAutoplay;
  window.resumeCarouselAutoplay = startAutoplay;

  updateSlide(0, false);
  startAutoplay();
}

// ==========================================
// 5. Lightbox Modal
// ==========================================
function initLightbox() {
  const modal = document.getElementById("lightboxModal");
  const backdrop = document.getElementById("lightboxBackdrop");
  const closeBtn = document.getElementById("lightboxClose");
  const modalImg = document.getElementById("lightboxImage");
  const modalCap = document.getElementById("lightboxCaption");

  if (!modal || !modalImg) return;

  function openLightbox(src, alt, caption) {
    modalImg.src = src;
    modalImg.alt = alt || "Captura ampliada de MyFlac";
    if (modalCap) modalCap.textContent = caption || "";
    modal.classList.add("active");
    modal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    isLightboxActive = true;
    if (window.pauseCarouselAutoplay) window.pauseCarouselAutoplay();
  }

  function closeLightbox() {
    modal.classList.remove("active");
    modal.setAttribute("aria-hidden", "true");
    modalImg.src = "";
    document.body.style.overflow = "";
    isLightboxActive = false;
    if (window.resumeCarouselAutoplay) window.resumeCarouselAutoplay();
  }

  document.querySelectorAll(".zoomable").forEach((el) => {
    el.addEventListener("click", () => {
      const img = el.querySelector("img");
      if (img) {
        const slide = el.closest(".carousel-slide");
        let caption = "";
        if (slide && slide.getAttribute("data-caption-key")) {
          const key = slide.getAttribute("data-caption-key");
          caption = (translations[currentLang] && translations[currentLang][key]) || el.getAttribute("data-caption") || "";
        } else {
          caption = el.getAttribute("data-caption") || img.alt || "";
        }
        modalImg.dataset.darkSrc = img.getAttribute("data-src-dark") || "";
        openLightbox(img.src, img.alt, caption);
      }
    });
  });

  if (closeBtn) closeBtn.addEventListener("click", closeLightbox);
  if (backdrop) backdrop.addEventListener("click", closeLightbox);

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && modal.classList.contains("active")) {
      closeLightbox();
    }
  });
}

// ==========================================
// 6. Clipboard Copy Engine
// ==========================================
function initCopyButtons() {
  document.querySelectorAll(".code-copy-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const textToCopy = btn.getAttribute("data-copy");
      if (!textToCopy) return;

      navigator.clipboard.writeText(textToCopy).then(() => {
        const originalText = btn.textContent;
        const successText = (translations[currentLang] && translations[currentLang].copied_text) || "¡Copiado!";
        btn.textContent = successText;
        btn.classList.add("copied");

        setTimeout(() => {
          btn.textContent = originalText;
          btn.classList.remove("copied");
        }, 2000);
      });
    });
  });
}

// ==========================================
// 7. Mobile Menu
// ==========================================
function initMobileMenu() {
  const toggle = document.getElementById("mobileToggle");
  const nav = document.getElementById("navMenu");

  if (toggle && nav) {
    toggle.addEventListener("click", () => {
      const expanded = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", !expanded);
      nav.classList.toggle("open", !expanded);
    });

    nav.querySelectorAll(".nav-link").forEach((link) => {
      link.addEventListener("click", () => {
        toggle.setAttribute("aria-expanded", "false");
        nav.classList.remove("open");
      });
    });
  }
}

// ==========================================
// 7b. FAQ Deep-Link Auto-Open (from MyFlac App)
// ==========================================
function openHashFaqItem() {
  const hash = window.location.hash;
  if (!hash || !hash.startsWith("#faq-")) return;
  const target = document.getElementById(hash.slice(1));
  if (target && target.tagName === "DETAILS") {
    document.querySelectorAll(".faq-item[open]").forEach((el) => {
      if (el !== target) el.open = false;
    });
    target.open = true;
    setTimeout(() => {
      target.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "center" });
    }, 80);
  }
}

// ==========================================
// 8. DOM Content Loaded
// ==========================================
document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  setLanguage(detectLanguage());

  // Selector de idioma plegado: pulsar el idioma activo abre o cierra la lista
  const langSwitcher = document.querySelector(".lang-switcher");
  const setLangMenuOpen = (open) => {
    if (!langSwitcher) return;
    langSwitcher.classList.toggle("open", open);
    const active = langSwitcher.querySelector(".lang-btn.active");
    if (active) active.setAttribute("aria-expanded", String(open));
  };
  document.addEventListener("click", (event) => {
    if (langSwitcher && !langSwitcher.contains(event.target)) setLangMenuOpen(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") setLangMenuOpen(false);
  });

  document.querySelectorAll(".lang-btn").forEach((link) => {
    link.addEventListener("click", (event) => {
      if (link.classList.contains("active")) {
        event.preventDefault();
        setLangMenuOpen(!langSwitcher.classList.contains("open"));
        return;
      }
      try { localStorage.setItem("myflac_lang_choice", link.getAttribute("data-lang")); } catch (e) {}
      if (window.location.hash) {
        event.preventDefault();
        window.location.href = link.href + window.location.hash;
      }
    });
  });

  const themeToggle = document.getElementById("themeToggle");
  if (themeToggle) {
    themeToggle.addEventListener("click", toggleTheme);
  }

  initCarousel();
  initLightbox();
  initCopyButtons();
  initMobileMenu();
  openHashFaqItem();
  window.addEventListener("hashchange", openHashFaqItem);
});
