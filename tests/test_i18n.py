"""Coherencia de las traducciones: toda clave usada en el código existe y está en todos los idiomas."""
import re
from pathlib import Path

from myflac import i18n
from myflac.config import SUPPORTED_LANGUAGES

PKG_DIR = Path(i18n.__file__).resolve().parent
# Llamadas con una clave literal: i18n.t("x.y"), t("x.y"), self._t("x.y")
KEY_CALL = re.compile(r"""\b_?t\(\s*["']([\w.\-]+)["']""")


def _used_keys() -> dict[str, list[str]]:
    used: dict[str, list[str]] = {}
    for path in PKG_DIR.rglob("*.py"):
        if path.name == "i18n.py":
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for key in KEY_CALL.findall(line):
                used.setdefault(key, []).append(f"{path.relative_to(PKG_DIR.parent)}:{lineno}")
    return used


def test_used_keys_are_defined():
    missing = {k: locs for k, locs in _used_keys().items() if k not in i18n.STRINGS}
    assert not missing, f"Claves de traducción sin definir: {missing}"


def test_every_key_has_all_languages():
    incomplete = {
        key: sorted(set(SUPPORTED_LANGUAGES) - set(entry))
        for key, entry in i18n.STRINGS.items()
        if not set(SUPPORTED_LANGUAGES) <= set(entry)
    }
    assert not incomplete, f"Traducciones incompletas: {incomplete}"
