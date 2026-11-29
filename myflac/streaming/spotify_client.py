"""Cliente de streaming e integración con el catálogo de Spotify para MyFlac."""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from gi.repository import GLib

from .. import i18n
from ..audio.track import AudioTrack
from ..logger import get_logger
from .qobuz_client import (
    QobuzAlbum,
    QobuzArtist,
    QobuzError,
    QobuzGenre,
    QobuzTrack,
    StreamInfo,
)

log = get_logger("streaming.spotify_client")

PATHFINDER_URL = "https://api-partner.spotify.com/pathfinder/v1/query"
SPCLIENT_URL = "https://gew1-spclient.spotify.com"
CONFIG_PATH = Path(GLib.get_user_config_dir()) / "myflac" / "spotify.json"
SPOTIFYD_CACHE_DIR = Path.home() / ".cache" / "spotifyd"

BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

# Client ID oficial de librespot / spotifyd y su único redirect_uri autorizado
DEFAULT_CLIENT_ID = "65b708073fc0480ea92a077233ca87bd"
DEFAULT_REDIRECT_URI = "http://127.0.0.1:8000/login"

# PersistedQuery SHA-256 hashes del cliente web oficial de Spotify
HASH_SEARCH_ALBUMS = "202cb3305e31e5a0767ba7925f28bd728cf8f8b0217e6da43909056071cd70e9"
HASH_SEARCH_PLAYLISTS = "d520014e748f9ea44f7707d8df1819867ac1205e8b7f3e28f22fe5fc858921b1"
HASH_SEARCH_ARTISTS = "7bf95d754fdbe32c8b161fbbe54d1ae50974900df4dce4c8f1afcbcad153224d"
HASH_GET_ALBUM = "0b6ce3511e1b02e4a40fa95440f992acbe85080eb308af9194322d708fc1914f"
HASH_FETCH_PLAYLIST = "21ea11a6ac75a5f3e01fd365d29c18e0a4a8b7dc09f89bbb5d73910190c6acaf"
HASH_LIBRARY_V3 = "390c78e5b951029bad359785e69b07b536a509c581cbcd0aded5e5067f187455"
HASH_LIBRARY_TRACKS = "087278b20b743578a6262c2b0b4bcd20d879c503cc359a2285baf083ef944240"
HASH_ARTIST_OVERVIEW = "eafb1620d783ece118e72fbfede2b0064483e029d3c1aafafa1c2de0e25a89e7"
HASH_ARTIST_DISCOGRAPHY = "5e07d323febb57b4a56a42abbf781490e58764aa45feb6e3dc0591564fc56599"

SPOTIFY_GENRES = [
    QobuzGenre(id=0, name="Todos los géneros", slug="all"),
    QobuzGenre(id=1, name="Rock", slug="Rock"),
    QobuzGenre(id=2, name="Jazz", slug="Jazz"),
    QobuzGenre(id=3, name="Classical", slug="Classical"),
    QobuzGenre(id=4, name="Electronic", slug="Electronic"),
    QobuzGenre(id=5, name="Pop", slug="Pop"),
    QobuzGenre(id=6, name="Indie", slug="Indie"),
    QobuzGenre(id=7, name="Blues", slug="Blues"),
    QobuzGenre(id=8, name="Soul & Funk", slug="Soul Funk"),
    QobuzGenre(id=9, name="Metal", slug="Metal"),
    QobuzGenre(id=10, name="Soundtracks", slug="Soundtrack"),
]

_B62_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _b62_to_hex(s: str) -> str:
    clean = s.split(":")[-1].strip()
    n = 0
    for c in clean:
        idx = _B62_ALPHABET.find(c)
        if idx < 0:
            return ""
        n = n * 62 + idx
    return f"{n:032x}"


class SpotifyAuthError(QobuzError):
    """La sesión de Spotify no es válida o ha caducado."""


class SpotifyClient:
    """Cliente nativo de Spotify para MyFlac con Pathfinder GraphQL y resolución de audio."""

    def __init__(self):
        self.client_id = DEFAULT_CLIENT_ID
        self.client_secret = ""
        self.redirect_uri = DEFAULT_REDIRECT_URI
        self.access_token = ""
        self.client_token = ""
        self.refresh_token = ""
        self.expires_at: float = 0.0

        self.user_id = ""
        self.user_display_name = ""
        self.user_email = ""
        self.subscription_label = "Spotify Premium"
        self.username = ""
        self.password = ""

        self.last_error = ""
        self.release_types = ("album", "epSingle", "compilation")
        self._lock = threading.Lock()
        self._fav_ids: dict[str, set[str]] = {"albums": set(), "tracks": set(), "artists": set()}

        self._load_config()
        if not self.access_token or time.time() >= self.expires_at:
            self._refresh_from_spotifyd()

    @property
    def is_logged_in(self) -> bool:
        return bool(self.access_token)

    def _find_spotifyd_bin(self) -> str | None:
        env_bin = os.environ.get("MYFLAC_SPOTIFYD_PATH")
        if env_bin and os.path.isfile(env_bin) and os.access(env_bin, os.X_OK):
            return env_bin
        repo_bin = Path(__file__).resolve().parents[2] / ".bin" / "spotifyd"
        if repo_bin.is_file() and os.access(repo_bin, os.X_OK):
            return str(repo_bin)
        return shutil.which("spotifyd")

    def _load_config(self):
        if not CONFIG_PATH.is_file():
            return
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                data = json.load(f)
            self.client_id = data.get("client_id") or DEFAULT_CLIENT_ID
            self.client_secret = data.get("client_secret", "")
            saved_redirect = data.get("redirect_uri") or DEFAULT_REDIRECT_URI
            # Forzar el redirect_uri válido si se usa el DEFAULT_CLIENT_ID
            if self.client_id == DEFAULT_CLIENT_ID or "8888/callback" in saved_redirect:
                self.redirect_uri = DEFAULT_REDIRECT_URI
            else:
                self.redirect_uri = saved_redirect
            self.access_token = data.get("access_token", "")
            self.client_token = data.get("client_token", "")
            self.refresh_token = data.get("refresh_token", "")
            self.expires_at = float(data.get("expires_at", 0.0))
            self.user_id = data.get("user_id", "")
            self.user_display_name = data.get("user_display_name", "")
            self.user_email = data.get("user_email", "")
            self.subscription_label = data.get("subscription_label") or "Spotify Premium"
            self.username = data.get("username", "")
            self.password = data.get("password", "")
            log.info("Configuración de Spotify cargada (conectado: %s)", self.is_logged_in)
        except Exception as e:
            log.warning("No se pudo leer la configuración de Spotify: %s", e)

    def _save_config(self):
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "redirect_uri": self.redirect_uri,
            "access_token": self.access_token,
            "client_token": self.client_token,
            "refresh_token": self.refresh_token,
            "expires_at": self.expires_at,
            "user_id": self.user_id,
            "user_display_name": self.user_display_name,
            "user_email": self.user_email,
            "subscription_label": self.subscription_label,
            "username": self.username,
            "password": self.password,
        }
        try:
            tmp_path = f"{CONFIG_PATH}.tmp.{os.getpid()}"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, CONFIG_PATH)
        except Exception as e:
            log.error("No se pudo guardar la configuración de Spotify: %s", e)

    def set_app_credentials(self, client_id: str, client_secret: str = "", redirect_uri: str = ""):
        cid = client_id.strip() or DEFAULT_CLIENT_ID
        self.client_id = cid
        self.client_secret = client_secret.strip()
        if cid == DEFAULT_CLIENT_ID:
            self.redirect_uri = DEFAULT_REDIRECT_URI
        else:
            self.redirect_uri = redirect_uri.strip() or DEFAULT_REDIRECT_URI
        self._save_config()

    def set_user_credentials(self, username: str, password: str):
        self.username = username.strip()
        self.password = password.strip()
        self._save_config()
        self._refresh_from_spotifyd()

    def logout(self):
        with self._lock:
            self.access_token = ""
            self.client_token = ""
            self.refresh_token = ""
            self.expires_at = 0.0
            self.user_id = ""
            self.user_display_name = ""
            self.user_email = ""
            self.username = ""
            self.password = ""
            self._save_config()

    # -------------------------------------------------------------------------
    # Extracción rápida de tokens desde spotifyd (Zeroconf / OAuth cache)
    # -------------------------------------------------------------------------
    def _refresh_from_spotifyd(self) -> bool:
        """Obtiene client_token y access_token usando las credenciales cacheadas de spotifyd."""
        bin_path = self._find_spotifyd_bin()
        if not bin_path:
            return False

        has_cache = (
            (SPOTIFYD_CACHE_DIR / "zeroconf" / "credentials.json").is_file()
            or (SPOTIFYD_CACHE_DIR / "oauth" / "credentials.json").is_file()
            or (SPOTIFYD_CACHE_DIR / "credentials.json").is_file()
        )
        if not has_cache and not (self.username and self.password):
            return False

        cmd = [
            bin_path,
            "--no-daemon",
            "-vv",
            "--backend",
            "pipe",
            "--device-name",
            "MyFlac",
        ]
        if self.username and self.password and not has_cache:
            cmd.extend(["--username", self.username, "--password", self.password])

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            client_tok = ""
            access_tok = ""
            auth_user = ""
            deadline = time.monotonic() + 4.0

            while time.monotonic() < deadline and proc.poll() is None:
                line = proc.stdout.readline() if proc.stdout else ""
                if not line:
                    time.sleep(0.03)
                    continue
                if "Got client token:" in line:
                    m = re.search(r'token:\s*"([^"]+)"', line)
                    if m:
                        client_tok = m.group(1)
                elif "Got auth token:" in line:
                    m = re.search(r'access_token:\s*"([^"]+)"', line)
                    if m:
                        access_tok = m.group(1)
                elif "Authenticated as" in line:
                    m = re.search(r"Authenticated as '([^']+)'", line)
                    if m:
                        auth_user = m.group(1)
                if client_tok and access_tok:
                    break

            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

            if access_tok and client_tok:
                self.access_token = access_tok
                self.client_token = client_tok
                self.expires_at = time.time() + 3300
                if auth_user:
                    self.user_id = auth_user
                    if not self.user_display_name:
                        self.user_display_name = auth_user
                self._save_config()
                log.info("Sesión de Spotify renovada vía spotifyd (usuario: %s)", self.user_display_name or "activo")
                return True
        except Exception as e:
            log.warning("No se pudo extraer token desde spotifyd: %s", e)
        return False

    # -------------------------------------------------------------------------
    # Flujo de autenticación OAuth 2.0 PKCE con navegador
    # -------------------------------------------------------------------------
    def login_interactive(self, open_url_callback: Callable[[str], None]):
        """Inicia el flujo OAuth PKCE en http://127.0.0.1:8000/login."""
        if self.client_id == DEFAULT_CLIENT_ID:
            self.redirect_uri = DEFAULT_REDIRECT_URI

        code_verifier = secrets.token_urlsafe(64)
        code_challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode()).digest())
            .decode()
            .rstrip("=")
        )
        state = secrets.token_urlsafe(16)

        parsed_redirect = urllib.parse.urlparse(self.redirect_uri)
        port = parsed_redirect.port or 8000
        callback_path = parsed_redirect.path or "/login"

        received_code: list[str] = []
        auth_error: list[str] = []
        got_response = threading.Event()

        class CallbackHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                p = urllib.parse.urlparse(self.path)
                if p.path == callback_path:
                    query = urllib.parse.parse_qs(p.query)
                    code = query.get("code", [""])[0]
                    ret_state = query.get("state", [""])[0]
                    err = query.get("error", [""])[0]

                    if err:
                        auth_error.append(f"Error de autorización: {err}")
                    elif ret_state != state:
                        auth_error.append("Fallo de seguridad (state CSRF no coincide)")
                    elif code:
                        received_code.append(code)

                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.end_headers()
                    html = (
                        "<html><body style='font-family:sans-serif; text-align:center; "
                        "padding-top:50px; background:#121212; color:#fff;'>"
                        "<h2>¡Conexión con Spotify completada!</h2>"
                        "<p style='color:#b3b3b3;'>Puedes cerrar esta pestaña y volver a MyFlac.</p>"
                        "</body></html>"
                    )
                    self.wfile.write(html.encode("utf-8"))
                    got_response.set()
                else:
                    self.send_response(404)
                    self.end_headers()

        class ReusableHTTPServer(http.server.HTTPServer):
            allow_reuse_address = True

        try:
            server = ReusableHTTPServer(("127.0.0.1", port), CallbackHandler)
            server.timeout = 1.0
        except Exception as e:
            raise QobuzError(f"No se pudo abrir el puerto local {port} para la autorización: {e}")

        scopes = (
            "streaming user-read-private user-read-email "
            "playlist-read-private playlist-read-collaborative "
            "user-library-read user-follow-read"
        )
        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri,
            "code_challenge_method": "S256",
            "code_challenge": code_challenge,
            "state": state,
            "scope": scopes,
        }
        auth_url = f"https://accounts.spotify.com/authorize?{urllib.parse.urlencode(params)}"
        open_url_callback(auth_url)

        start_time = time.time()
        while not got_response.is_set() and time.time() - start_time < 120:
            server.handle_request()

        server.server_close()

        if auth_error:
            raise QobuzError(auth_error[0])
        if not received_code:
            raise QobuzError("Tiempo de espera agotado sin respuesta del navegador")

        self._exchange_code_for_token(received_code[0], code_verifier)
        if not self.client_token:
            self._refresh_from_spotifyd()

    def _exchange_code_for_token(self, code: str, code_verifier: str):
        token_url = "https://accounts.spotify.com/api/token"
        data = {
            "client_id": self.client_id,
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.redirect_uri,
            "code_verifier": code_verifier,
        }
        req = urllib.request.Request(
            token_url,
            data=urllib.parse.urlencode(data).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": BROWSER_UA},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            self.access_token = res.get("access_token", "")
            self.refresh_token = res.get("refresh_token", "")
            expires_in = float(res.get("expires_in", 3600))
            self.expires_at = time.time() + expires_in - 60
            self._save_config()
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            raise QobuzError(f"Error canjeando token de Spotify ({e.code}): {body}")

    def _ensure_access_token(self):
        with self._lock:
            if self.access_token and time.time() < self.expires_at:
                return
            if self.refresh_token:
                try:
                    token_url = "https://accounts.spotify.com/api/token"
                    data = {
                        "client_id": self.client_id,
                        "grant_type": "refresh_token",
                        "refresh_token": self.refresh_token,
                    }
                    req = urllib.request.Request(
                        token_url,
                        data=urllib.parse.urlencode(data).encode("utf-8"),
                        headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": BROWSER_UA},
                    )
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        res = json.loads(resp.read().decode("utf-8"))
                    self.access_token = res.get("access_token", "")
                    if "refresh_token" in res:
                        self.refresh_token = res["refresh_token"]
                    expires_in = float(res.get("expires_in", 3600))
                    self.expires_at = time.time() + expires_in - 60
                    self._save_config()
                except Exception as e:
                    log.warning("No se pudo refrescar token OAuth de Spotify: %s", e)

            if not self.access_token or time.time() >= self.expires_at:
                self._refresh_from_spotifyd()

            if not self.access_token:
                raise SpotifyAuthError("No hay sesión activa de Spotify")

    # -------------------------------------------------------------------------
    # Consultas GraphQL (Pathfinder API) y spclient
    # -------------------------------------------------------------------------
    def _headers(self) -> dict[str, str]:
        h = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
            "Content-Type": "application/json;charset=UTF-8",
            "app-platform": "WebPlayer",
            "Origin": "https://open.spotify.com",
            "Referer": "https://open.spotify.com/",
            "User-Agent": BROWSER_UA,
        }
        if self.client_token:
            h["client-token"] = self.client_token
        return h

    def _pathfinder_query(self, operation_name: str, sha256_hash: str, variables: dict[str, Any]) -> dict[str, Any]:
        self._ensure_access_token()
        payload = {
            "variables": variables,
            "operationName": operation_name,
            "extensions": {
                "persistedQuery": {
                    "version": 1,
                    "sha256Hash": sha256_hash,
                }
            },
        }
        body_bytes = json.dumps(payload).encode("utf-8")
        for attempt in range(2):
            req = urllib.request.Request(PATHFINDER_URL, data=body_bytes, headers=self._headers(), method="POST")
            try:
                with urllib.request.urlopen(req, timeout=12) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="replace")
                if e.code in (401, 403) and attempt == 0:
                    log.info("Renovando tokens de Spotify tras HTTP %d en %s...", e.code, operation_name)
                    self.expires_at = 0.0
                    self._refresh_from_spotifyd()
                    continue
                log.error("Error Pathfinder %s (%d): %s", operation_name, e.code, err_body[:240])
                if e.code == 401:
                    raise SpotifyAuthError("La sesión de Spotify ha caducado")
                raise QobuzError(f"Error de Spotify ({e.code})")
            except Exception as e:
                log.error("Excepción Pathfinder %s: %s", operation_name, e)
                raise QobuzError(f"Error de conexión con Spotify: {e}")
        return {}

    def _spclient_get(self, path: str) -> dict[str, Any]:
        self._ensure_access_token()
        url = f"{SPCLIENT_URL}{path}"
        req = urllib.request.Request(url, headers=self._headers())
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    # -------------------------------------------------------------------------
    # Catálogo, listas y biblioteca del usuario
    # -------------------------------------------------------------------------
    def get_genres(self) -> list[QobuzGenre]:
        return list(SPOTIFY_GENRES)

    def _genre_slug(self, genre_id: int) -> str:
        for g in SPOTIFY_GENRES:
            if g.id == genre_id and g.id != 0:
                return g.slug
        return ""

    def get_featured_albums(self, category: str = "new-releases", genre_id: int = 0, limit: int = 30) -> list[QobuzAlbum]:
        """Carga novedades, listas destacadas o listas de usuario."""
        self.last_error = ""
        genre_term = self._genre_slug(genre_id)
        try:
            if category == "playlists":
                return self.get_user_playlists()
            if category == "featured":
                query = f"{genre_term} Hits".strip() if genre_term else "Top Hits"
                return self._search_playlists(query, limit=limit)
            # "new-releases" por defecto
            query = f"{genre_term} tag:new".strip() if genre_term else "tag:new"
            albums = self._search_albums(query, limit=limit)
            if not albums and genre_term:
                albums = self._search_albums(genre_term, limit=limit)
            return albums
        except Exception as e:
            log.warning("Error cargando destacados de Spotify (%s): %s", category, e)
            self.last_error = str(e)
            return []

    def _search_albums(self, query: str, limit: int = 24) -> list[QobuzAlbum]:
        res = self._pathfinder_query(
            "searchAlbums",
            HASH_SEARCH_ALBUMS,
            {
                "searchTerm": query,
                "offset": 0,
                "limit": limit,
                "numberOfTopResults": 5,
                "includeAudiobooks": False,
                "includePreReleases": False,
            },
        )
        items = (
            res.get("data", {})
            .get("searchV2", {})
            .get("albumsV2", {})
            .get("items", [])
        )
        albums: list[QobuzAlbum] = []
        for it in items:
            alb = self._parse_pathfinder_album(it.get("data") or {})
            if alb:
                albums.append(alb)
        return albums

    def _search_playlists(self, query: str, limit: int = 24) -> list[QobuzAlbum]:
        res = self._pathfinder_query(
            "searchPlaylists",
            HASH_SEARCH_PLAYLISTS,
            {
                "searchTerm": query,
                "offset": 0,
                "limit": limit,
                "numberOfTopResults": 5,
            },
        )
        items = (
            res.get("data", {})
            .get("searchV2", {})
            .get("playlists", {})
            .get("items", [])
        )
        playlists: list[QobuzAlbum] = []
        for it in items:
            pl = self._parse_pathfinder_playlist(it.get("data") or {})
            if pl:
                playlists.append(pl)
        return playlists

    def get_user_playlists(self) -> list[QobuzAlbum]:
        """Obtiene las listas de reproducción de la biblioteca del usuario."""
        self.last_error = ""
        try:
            res = self._pathfinder_query(
                "libraryV3",
                HASH_LIBRARY_V3,
                {
                    "filters": ["Playlists"],
                    "order": None,
                    "textFilter": "",
                    "features": ["LIKED_SONGS", "YOUR_EPISODES_V2", "PRERELEASES", "EVENTS"],
                    "limit": 50,
                    "offset": 0,
                    "flatten": False,
                    "expandedFolders": [],
                    "folderUri": None,
                    "includeFoldersWhenFlattening": True,
                },
            )
            items = (
                res.get("data", {})
                .get("me", {})
                .get("libraryV3", {})
                .get("items", [])
            )
            playlists: list[QobuzAlbum] = []
            for entry in items:
                item_wrap = entry.get("item") or {}
                data = item_wrap.get("data") or {}
                uri = item_wrap.get("_uri") or data.get("uri") or ""
                if data.get("__typename") == "Playlist" or ":playlist:" in uri:
                    pl = self._parse_pathfinder_playlist(data, fallback_uri=uri)
                    if pl:
                        playlists.append(pl)
            return playlists
        except Exception as e:
            log.warning("Error obteniendo playlists del usuario en Spotify: %s", e)
            self.last_error = str(e)
            return []

    def search_catalog(self, query: str) -> list[QobuzAlbum]:
        """Búsqueda de álbumes en el catálogo de Spotify."""
        if not query.strip():
            return []
        self.last_error = ""
        try:
            return self._search_albums(query.strip(), limit=50)
        except Exception as e:
            log.warning("Error buscando álbumes en Spotify para '%s': %s", query, e)
            self.last_error = str(e)
            return []

    def search_artists(self, query: str) -> list[QobuzArtist]:
        """Búsqueda de artistas en el catálogo de Spotify."""
        if not query.strip():
            return []
        try:
            res = self._pathfinder_query(
                "searchArtists",
                HASH_SEARCH_ARTISTS,
                {
                    "searchTerm": query.strip(),
                    "offset": 0,
                    "limit": 12,
                    "numberOfTopResults": 5,
                },
            )
            items = (
                res.get("data", {})
                .get("searchV2", {})
                .get("artists", {})
                .get("items", [])
            )
            artists: list[QobuzArtist] = []
            for it in items:
                art = self._parse_pathfinder_artist(it.get("data") or {})
                if art:
                    artists.append(art)
            return artists
        except Exception as e:
            log.warning("Error buscando artistas en Spotify para '%s': %s", query, e)
            return []

    def get_album(self, album_id: str) -> QobuzAlbum:
        """Carga los detalles completos y las pistas de un álbum de Spotify."""
        clean_id = str(album_id).split(":")[-1]
        res = self._pathfinder_query(
            "getAlbum",
            HASH_GET_ALBUM,
            {
                "uri": f"spotify:album:{clean_id}",
                "locale": "",
                "offset": 0,
                "limit": 100,
            },
        )
        union = res.get("data", {}).get("albumUnion") or {}
        alb = self._parse_pathfinder_album(union, fallback_id=clean_id)
        if not alb:
            raise QobuzError(f"No se pudo cargar el álbum {album_id}")

        tracks_items = union.get("tracksV2", {}).get("items", [])
        parsed_tracks: list[QobuzTrack] = []
        for idx, item in enumerate(tracks_items, start=1):
            t_data = item.get("track") or {}
            pt = self._parse_pathfinder_track(t_data, alb, default_num=idx)
            if pt:
                parsed_tracks.append(pt)
        alb.tracks = parsed_tracks
        alb.tracks_count = len(parsed_tracks)
        return alb

    def get_playlist(self, playlist_id: str) -> QobuzAlbum:
        """Carga las pistas de una playlist de Spotify como si fuera un álbum."""
        clean_id = str(playlist_id).split(":")[-1]
        res = self._pathfinder_query(
            "fetchPlaylist",
            HASH_FETCH_PLAYLIST,
            {
                "uri": f"spotify:playlist:{clean_id}",
                "offset": 0,
                "limit": 100,
                "enableWatchFeedEntrypoint": False,
            },
        )
        pl_data = res.get("data", {}).get("playlistV2") or {}
        alb = self._parse_pathfinder_playlist(pl_data, fallback_uri=f"spotify:playlist:{clean_id}")
        if not alb:
            raise QobuzError(f"No se pudo cargar la playlist {playlist_id}")

        content_items = pl_data.get("content", {}).get("items", [])
        parsed_tracks: list[QobuzTrack] = []
        for idx, item in enumerate(content_items, start=1):
            t_data = (item.get("itemV2") or {}).get("data") or {}
            pt = self._parse_pathfinder_track(t_data, alb, default_num=idx)
            if pt:
                parsed_tracks.append(pt)
        alb.tracks = parsed_tracks
        alb.tracks_count = len(parsed_tracks)
        return alb

    def get_favorite_albums(self) -> list[QobuzAlbum]:
        """Obtiene los álbumes guardados en la biblioteca del usuario."""
        try:
            res = self._pathfinder_query(
                "libraryV3",
                HASH_LIBRARY_V3,
                {
                    "filters": ["Albums"],
                    "order": None,
                    "textFilter": "",
                    "features": ["LIKED_SONGS", "YOUR_EPISODES_V2", "PRERELEASES", "EVENTS"],
                    "limit": 50,
                    "offset": 0,
                    "flatten": False,
                    "expandedFolders": [],
                    "folderUri": None,
                    "includeFoldersWhenFlattening": True,
                },
            )
            items = (
                res.get("data", {})
                .get("me", {})
                .get("libraryV3", {})
                .get("items", [])
            )
            albums: list[QobuzAlbum] = []
            for entry in items:
                item_wrap = entry.get("item") or {}
                data = item_wrap.get("data") or {}
                uri = item_wrap.get("_uri") or data.get("uri") or ""
                alb = self._parse_pathfinder_album(data, fallback_id=uri.split(":")[-1] if uri else "")
                if alb:
                    self._fav_ids["albums"].add(str(alb.id))
                    albums.append(alb)
            return albums
        except Exception as e:
            log.warning("Error obteniendo álbumes favoritos de Spotify: %s", e)
            return []

    def get_favorite_tracks(self) -> list[QobuzTrack]:
        """Obtiene las canciones que gustan al usuario (Liked Songs)."""
        try:
            res = self._pathfinder_query(
                "fetchLibraryTracks",
                HASH_LIBRARY_TRACKS,
                {"offset": 0, "limit": 100},
            )
            items = (
                res.get("data", {})
                .get("me", {})
                .get("library", {})
                .get("tracks", {})
                .get("items", [])
            )
            dummy_album = QobuzAlbum(
                id="liked",
                title="Canciones que te gustan",
                artist="Spotify",
                cover_url="",
                release_date="",
                hires=False,
                maximum_bit_depth=16,
                maximum_sampling_rate=44.1,
                genre_id=0,
            )
            tracks: list[QobuzTrack] = []
            for idx, entry in enumerate(items, start=1):
                t_wrap = entry.get("track") or {}
                t_data = t_wrap.get("data") or {}
                uri = t_wrap.get("_uri") or t_data.get("uri") or ""
                if uri and "uri" not in t_data:
                    t_data = dict(t_data, uri=uri)
                pt = self._parse_pathfinder_track(t_data, dummy_album, default_num=idx)
                if pt:
                    self._fav_ids["tracks"].add(str(pt.id))
                    tracks.append(pt)
            return tracks
        except Exception as e:
            log.warning("Error obteniendo pistas favoritas de Spotify: %s", e)
            return []

    def get_favorite_artists(self) -> list[QobuzArtist]:
        """Obtiene los artistas seguidos por el usuario."""
        try:
            res = self._pathfinder_query(
                "libraryV3",
                HASH_LIBRARY_V3,
                {
                    "filters": ["Artists"],
                    "order": None,
                    "textFilter": "",
                    "features": ["LIKED_SONGS", "YOUR_EPISODES_V2", "PRERELEASES", "EVENTS"],
                    "limit": 50,
                    "offset": 0,
                    "flatten": False,
                    "expandedFolders": [],
                    "folderUri": None,
                    "includeFoldersWhenFlattening": True,
                },
            )
            items = (
                res.get("data", {})
                .get("me", {})
                .get("libraryV3", {})
                .get("items", [])
            )
            artists: list[QobuzArtist] = []
            for entry in items:
                item_wrap = entry.get("item") or {}
                data = item_wrap.get("data") or {}
                uri = item_wrap.get("_uri") or data.get("uri") or ""
                if uri and "uri" not in data:
                    data = dict(data, uri=uri)
                art = self._parse_pathfinder_artist(data)
                if art:
                    self._fav_ids["artists"].add(str(art.id))
                    artists.append(art)
            return artists
        except Exception as e:
            log.warning("Error obteniendo artistas favoritos de Spotify: %s", e)
            return []

    def get_artist(self, artist_id: Any) -> QobuzArtist | None:
        clean_id = str(artist_id).split(":")[-1]
        if not clean_id:
            return None
        try:
            res = self._pathfinder_query(
                "queryArtistOverview",
                HASH_ARTIST_OVERVIEW,
                {"uri": f"spotify:artist:{clean_id}", "locale": ""},
            )
            union = res.get("data", {}).get("artistUnion") or {}
            return self._parse_pathfinder_artist(union, fallback_id=clean_id)
        except Exception as e:
            log.warning("Error obteniendo artista %s en Spotify: %s", artist_id, e)
            return None

    def get_artist_releases(self, artist_id: Any, release_type: str = "album") -> list[QobuzAlbum]:
        clean_id = str(artist_id).split(":")[-1]
        if not clean_id:
            return []
        op_map = {
            "album": ("queryArtistDiscographyAlbums", "albums"),
            "epSingle": ("queryArtistDiscographySingles", "singles"),
            "compilation": ("queryArtistDiscographyCompilations", "compilations"),
        }
        op_name, section_key = op_map.get(release_type, ("queryArtistDiscographyAlbums", "albums"))
        try:
            albums: list[QobuzAlbum] = []
            seen_ids: set[str] = set()
            offset = 0
            page_size = 50
            artist_name = ""

            while offset < 300:
                res = self._pathfinder_query(
                    op_name,
                    HASH_ARTIST_DISCOGRAPHY,
                    {
                        "uri": f"spotify:artist:{clean_id}",
                        "offset": offset,
                        "limit": page_size,
                        "order": "DATE_DESC",
                    },
                )
                union = res.get("data", {}).get("artistUnion") or {}
                if not artist_name:
                    artist_name = (union.get("profile") or {}).get("name") or ""
                section = (union.get("discography") or {}).get(section_key) or {}
                groups = section.get("items") or []
                total_count = int(section.get("totalCount") or 0)
                if not groups:
                    break

                for grp in groups:
                    releases = (grp.get("releases") or {}).get("items") or []
                    if not releases:
                        continue
                    # Tomar la edición principal del grupo de lanzamiento (evita duplicados idénticos)
                    rel = releases[0]
                    alb = self._parse_pathfinder_album(rel, default_artist=artist_name)
                    if alb and alb.id not in seen_ids:
                        seen_ids.add(alb.id)
                        alb.artist_id = clean_id  # type: ignore[assignment]
                        albums.append(alb)

                offset += len(groups)
                if offset >= total_count:
                    break

            return albums
        except Exception as e:
            log.warning("Error obteniendo discografía de %s en Spotify: %s", artist_id, e)
            return []

    # -------------------------------------------------------------------------
    # Resolución de audio independiente (sin cruces con Qobuz)
    # -------------------------------------------------------------------------
    def get_stream_info(self, q_track: QobuzTrack) -> StreamInfo:
        """Resuelve el stream de audio para una pista de Spotify sin depender de Qobuz."""
        import importlib.util
        import sys

        yt_dlp = shutil.which("yt-dlp")
        cmd_prefix = [yt_dlp] if yt_dlp else (
            [sys.executable, "-m", "yt_dlp"] if importlib.util.find_spec("yt_dlp") else None
        )
        if cmd_prefix:
            query = f"ytsearch1:{q_track.artist} - {q_track.title} audio"
            try:
                res = subprocess.run(
                    [*cmd_prefix, "--no-playlist", "-f", "bestaudio", "-g", query],
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False,
                )
                url = (res.stdout or "").strip().splitlines()[0] if res.stdout else ""
                if url.startswith("http"):
                    log.info("Pista Spotify '%s' resuelta vía stream directo", q_track.title)
                    return StreamInfo(
                        url=url,
                        mime_type="audio/webm",
                        bit_depth=16,
                        sample_rate=44100,
                        format_id=5,
                    )
            except Exception as e:
                log.warning("Error resolviendo stream para '%s': %s", q_track.title, e)

        raise QobuzError(f"No se pudo obtener el stream de audio para '{q_track.title}'")

    def to_audio_track(self, q_track: QobuzTrack) -> AudioTrack:
        """Convierte un QobuzTrack de Spotify en un AudioTrack para el motor GStreamer."""
        clean_id = str(q_track.id).split(":")[-1]
        track = AudioTrack(
            filepath="",
            filename=f"spotify_{clean_id}.ogg",
            title=q_track.title,
            artist=q_track.artist,
            album=q_track.album_title,
            album_artist=q_track.artist,
            track_number=q_track.track_number,
            duration=q_track.duration,
            sample_rate=q_track.sample_rate or 44100,
            bits_per_sample=q_track.bit_depth or 16,
            channels=2,
            bitrate=320000,
            format_name="Spotify",
            cover_url=q_track.cover_url,
            is_stream=True,
        )
        track.stream_resolver = lambda: self.get_stream_info(q_track)
        track.stream_id = f"spotify:{clean_id}"
        return track

    # -------------------------------------------------------------------------
    # Métodos auxiliares de parseo (Pathfinder GraphQL)
    # -------------------------------------------------------------------------
    def _best_image(self, sources: list[dict[str, Any]]) -> str:
        if not sources:
            return ""
        best = max(sources, key=lambda s: int(s.get("width") or 0))
        return best.get("url") or sources[0].get("url") or ""

    def _parse_pathfinder_album(
        self,
        data: dict[str, Any],
        fallback_id: str = "",
        default_artist: str = "",
    ) -> QobuzAlbum | None:
        if not data or data.get("__typename") in ("NotFound", "GenericError"):
            return None
        uri = data.get("uri") or fallback_id
        album_id = str(uri).split(":")[-1] if uri else ""
        if not album_id:
            return None

        title = data.get("name") or "Álbum"
        artist_items = (data.get("artists") or {}).get("items") or []
        artists: list[str] = []
        first_artist_id = ""
        for a in artist_items:
            prof = a.get("profile") or {}
            name = prof.get("name") or a.get("name") or ""
            if name:
                artists.append(name)
            if not first_artist_id and a.get("uri"):
                first_artist_id = str(a["uri"]).split(":")[-1]
        artist_str = ", ".join(artists) or default_artist or "Varios Artistas"

        sources = (data.get("coverArt") or {}).get("sources") or []
        cover_url = self._best_image(sources)

        date_info = data.get("date") or {}
        year = str(date_info.get("year") or date_info.get("isoString") or "")[:4]
        rel_type = str(data.get("type") or "album").lower()

        alb = QobuzAlbum(
            id=album_id,
            title=title,
            artist=artist_str,
            cover_url=cover_url,
            release_date=year,
            hires=False,
            maximum_bit_depth=16,
            maximum_sampling_rate=44.1,
            genre_id=0,
            kind="album",
            tracks_count=int((data.get("tracksV2") or {}).get("totalCount") or 0),
            release_type=rel_type,
            artist_id=first_artist_id,  # type: ignore[arg-type]
        )
        alb._custom_badge = "320 kbps"  # type: ignore[attr-defined]
        return alb

    def _parse_pathfinder_playlist(self, data: dict[str, Any], fallback_uri: str = "") -> QobuzAlbum | None:
        if not data or data.get("__typename") in ("NotFound", "GenericError"):
            return None
        uri = data.get("uri") or fallback_uri
        p_id = str(uri).split(":")[-1] if uri else ""
        if not p_id:
            return None

        title = data.get("name") or "Lista de Spotify"
        owner = ((data.get("ownerV2") or {}).get("data") or {}).get("name") or "Spotify"
        img_items = (data.get("images") or {}).get("items") or []
        sources = img_items[0].get("sources") if img_items else []
        cover_url = self._best_image(sources or [])
        total = int((data.get("content") or {}).get("totalCount") or 0)

        return QobuzAlbum(
            id=f"playlist:{p_id}",
            title=title,
            artist=owner,
            cover_url=cover_url,
            release_date="",
            hires=False,
            maximum_bit_depth=16,
            maximum_sampling_rate=44.1,
            genre_id=0,
            kind="playlist",
            tracks_count=total,
        )

    def _parse_pathfinder_track(
        self,
        t: dict[str, Any],
        parent_album: QobuzAlbum,
        default_num: int = 1,
    ) -> QobuzTrack | None:
        if not t or t.get("__typename") in ("NotFound", "GenericError", "RestrictedContent"):
            return None
        uri = t.get("uri") or ""
        if ":track:" not in uri and t.get("__typename") != "Track":
            return None
        t_id = str(uri).split(":")[-1]
        if not t_id:
            return None

        title = t.get("name") or "Pista"
        artist_items = (t.get("artists") or {}).get("items") or []
        artists: list[str] = []
        first_artist_id = ""
        for a in artist_items:
            prof = a.get("profile") or {}
            name = prof.get("name") or a.get("name") or ""
            if name:
                artists.append(name)
            if not first_artist_id and a.get("uri"):
                first_artist_id = str(a["uri"]).split(":")[-1]
        artist_str = ", ".join(artists) or parent_album.artist

        dur_obj = t.get("duration") or t.get("trackDuration") or {}
        duration = float(dur_obj.get("totalMilliseconds") or 0.0) / 1000.0
        num = int(t.get("trackNumber") or default_num)

        alb_of_track = t.get("albumOfTrack") or {}
        album_title = alb_of_track.get("name") or parent_album.title
        alb_uri = alb_of_track.get("uri") or ""
        album_id = str(alb_uri).split(":")[-1] if alb_uri else (parent_album.id if parent_album.kind == "album" else "")

        cover_sources = (alb_of_track.get("coverArt") or {}).get("sources") or []
        cover_url = self._best_image(cover_sources) or parent_album.cover_url

        return QobuzTrack(
            id=t_id,  # type: ignore[arg-type]
            title=title,
            artist=artist_str,
            album_title=album_title,
            duration=duration,
            track_number=num,
            hires=False,
            bit_depth=16,
            sample_rate=44100,
            cover_url=cover_url,
            streamable=True,
            album_id=album_id,
            artist_id=first_artist_id or parent_album.artist_id,  # type: ignore[arg-type]
        )

    def _parse_pathfinder_artist(self, data: dict[str, Any], fallback_id: str = "") -> QobuzArtist | None:
        if not data or data.get("__typename") in ("NotFound", "GenericError"):
            return None
        uri = data.get("uri") or data.get("id") or fallback_id
        art_id = str(uri).split(":")[-1] if uri else ""
        if not art_id:
            return None
        name = (data.get("profile") or {}).get("name") or data.get("name") or ""
        if not name:
            return None
        sources = ((data.get("visuals") or {}).get("avatarImage") or {}).get("sources") or []
        image_url = self._best_image(sources)
        return QobuzArtist(
            id=art_id,  # type: ignore[arg-type]
            name=name,
            image_url=image_url,
            albums_count=0,
        )

    # -------------------------------------------------------------------------
    # Favoritos en memoria / biblioteca
    # -------------------------------------------------------------------------
    def is_favorite(self, kind: str, item_id: Any) -> bool:
        clean = str(item_id).split(":")[-1]
        return clean in self._fav_ids.get(kind, set())

    def set_favorite(self, kind: str, item_id: Any, add: bool):
        clean = str(item_id).split(":")[-1]
        s = self._fav_ids.setdefault(kind, set())
        if add:
            s.add(clean)
        else:
            s.discard(clean)

    def load_favorite_ids(self):
        pass


_client_instance: SpotifyClient | None = None
_client_lock = threading.Lock()


def get_spotify_client() -> SpotifyClient:
    global _client_instance
    with _client_lock:
        if _client_instance is None:
            _client_instance = SpotifyClient()
        return _client_instance
