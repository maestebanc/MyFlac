"""Preferencia de modo exclusivo guardada por dispositivo."""
from myflac.config import is_device_exclusive_enabled, set_device_exclusive_enabled

IFI = "alsa_output.usb-iFi-00.analog-stereo"


def test_exclusive_is_remembered_per_device_and_survives_node_suffix():
    cfg = {}
    set_device_exclusive_enabled(cfg, IFI + ".3", True)
    # WirePlumber recrea el nodo con otro sufijo .N: la preferencia debe seguir aplicándose
    assert is_device_exclusive_enabled(cfg, IFI)
    assert is_device_exclusive_enabled(cfg, IFI + ".5")
    assert not is_device_exclusive_enabled(cfg, "alsa_output.pci-hdmi-stereo")
    set_device_exclusive_enabled(cfg, IFI, False)
    assert not is_device_exclusive_enabled(cfg, IFI + ".3")


def test_default_output_never_exclusive():
    cfg = {"exclusive_devices": ["default"]}
    set_device_exclusive_enabled(cfg, "default", True)
    assert not is_device_exclusive_enabled(cfg, "default")


def test_streaming_services_defaults():
    """Qobuz, Spotify y Roon activos por defecto; TIDAL condicionado hasta pase a producción."""
    from myflac import config
    assert config.DEFAULTS["qobuz_enabled"] is True
    assert config.DEFAULTS["spotify_enabled"] is True
    assert config.SPOTIFY_AVAILABLE is True
    assert config.DEFAULTS["roon_enabled"] is True
    assert config.ROON_AVAILABLE is True
    assert config.DEFAULTS["tidal_enabled"] is False
    assert config.TIDAL_AVAILABLE is False


def test_library_setup_defaults():
    """Valores por defecto para la configuración inicial y vista."""
    from myflac import config
    assert config.DEFAULTS["library_setup_dismissed"] is False
    assert config.DEFAULTS["last_view"] == "library"
    assert config.DEFAULTS["last_session"] == {}


def test_system_language_detection_falls_back_to_english(monkeypatch):
    """Español y catalán se respetan; cualquier otro idioma del sistema abre la app en inglés."""
    from myflac import config
    import locale

    monkeypatch.setattr(locale, "getlocale", lambda *a: (None, None))
    cases = {
        "es_ES.UTF-8": "es",
        "ca_ES.UTF-8": "ca",
        "en_GB.UTF-8": "en",
        "de_DE.UTF-8": "en",
        "fr_FR.UTF-8": "en",
        "nl_NL.UTF-8": "en",
    }
    for lang, expected in cases.items():
        for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
            monkeypatch.delenv(var, raising=False)
        monkeypatch.setenv("LANG", lang)
        assert config._detect_system_language() == expected, lang

    # LANGUAGE admite una lista de preferencias: se usa la primera soportada
    monkeypatch.setenv("LANGUAGE", "de:ca:en")
    assert config._detect_system_language() == "ca"
