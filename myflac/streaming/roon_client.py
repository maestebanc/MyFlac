"""Cliente nativo de Roon (SOOD + MOO/1 WebSocket API) y receptor Bit-Perfect Roon Bridge (SlimProto)."""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import re
import select
import socket
import socketserver
import struct
import threading
import time
import urllib.parse
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from gi.repository import GLib

from .. import __version__, i18n
from ..audio.track import AudioTrack
from ..logger import get_logger
from .qobuz_client import QobuzAlbum, QobuzArtist, QobuzError, QobuzGenre, QobuzTrack

log = get_logger("streaming.roon_client")

CONFIG_PATH = Path(GLib.get_user_config_dir()) / "myflac" / "roon.json"

SOOD_PORT = 9003
SOOD_MULTICAST_IP = "239.255.90.90"
ROON_SERVICE_ID = "00720724-5143-4a9b-abac-0e50cba674bb"
SLIMPROTO_PORT = 3483

SVC_REGISTRY = "com.roonlabs.registry:1"
SVC_TRANSPORT = "com.roonlabs.transport:2"
SVC_BROWSE = "com.roonlabs.browse:1"
SVC_PING = "com.roonlabs.ping:1"

EXTENSION_ID = "com.maestebanc.myflac.roon"

# Tabla oficial de frecuencias de muestreo de SlimProto / Squeezelite (pcm.c)
SLIM_SAMPLE_RATES = [
    11025, 22050, 32000, 44100, 48000, 8000, 12000, 16000, 24000, 96000,
    88200, 176400, 192000, 352800, 384000, 0, 705600, 768000, 1411200, 1536000,
]


@dataclass
class RoonServerInfo:
    host: str
    port: int
    name: str
    version: str = ""
    unique_id: str = ""


# =============================================================================
# 1. Descubrimiento automático en red local (Protocolo UDP SOOD de Roon)
# =============================================================================
def _encode_sood_query() -> bytes:
    tid = str(uuid.uuid4()).encode("utf-8")
    svc = ROON_SERVICE_ID.encode("utf-8")
    msg = bytearray(b"SOOD\x02Q")
    for k, v in ((b"query_service_id", svc), (b"_tid", tid)):
        msg.append(len(k))
        msg.extend(k)
        msg.extend(len(v).to_bytes(2, "big"))
        msg.extend(v)
    return bytes(msg)


def _parse_sood_packet(data: bytes) -> dict[str, str] | None:
    if len(data) < 6 or not data.startswith(b"SOOD\x02R"):
        return None
    pos = 6
    props: dict[str, str] = {}
    try:
        while pos < len(data):
            klen = data[pos]
            pos += 1
            if pos + klen > len(data):
                return None
            key = data[pos : pos + klen].decode("utf-8", errors="replace")
            pos += klen
            if pos + 2 > len(data):
                return None
            vlen = int.from_bytes(data[pos : pos + 2], "big")
            pos += 2
            if vlen == 0xFFFF:
                props[key] = ""
                continue
            if pos + vlen > len(data):
                return None
            val = data[pos : pos + vlen].decode("utf-8", errors="replace")
            pos += vlen
            props[key] = val
    except Exception:
        return None
    return props


def discover_roon_servers(timeout: float = 2.0) -> list[RoonServerInfo]:
    """Descubre servidores Roon Core activos en la red local mediante SOOD (puerto UDP 9003)."""
    found: dict[str, RoonServerInfo] = {}
    query = _encode_sood_query()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 32)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            sock.sendto(query, (SOOD_MULTICAST_IP, SOOD_PORT))
        except OSError:
            pass
        try:
            sock.sendto(query, ("255.255.255.255", SOOD_PORT))
        except OSError:
            pass

        deadline = time.monotonic() + timeout
        while True:
            rem = deadline - time.monotonic()
            if rem <= 0:
                break
            sock.settimeout(rem)
            try:
                data, addr = sock.recvfrom(2048)
            except socket.timeout:
                break
            except OSError:
                break
            props = _parse_sood_packet(data)
            if not props:
                continue
            uid = props.get("unique_id") or addr[0]
            port_str = props.get("http_port") or "9330"
            try:
                port = int(port_str)
            except ValueError:
                port = 9330
            if uid not in found:
                found[uid] = RoonServerInfo(
                    host=addr[0],
                    port=port,
                    name=props.get("name") or f"Roon ({addr[0]})",
                    version=props.get("display_version") or "",
                    unique_id=uid,
                )
    finally:
        sock.close()
    return list(found.values())


# =============================================================================
# 2. Cliente WebSocket RFC 6455 ligero + Protocolo MOO/1 de Roon
# =============================================================================
class _MooWebSocket:
    """Conexión WebSocket binaria pura (stdlib) para el protocolo MOO/1 de Roon Core."""

    def __init__(
        self,
        host: str,
        port: int,
        on_registered: Callable[[dict[str, Any]], None],
        on_disconnected: Callable[[], None],
    ):
        self.host = host
        self.port = port
        self._on_registered = on_registered
        self._on_disconnected = on_disconnected

        self._sock: socket.socket | None = None
        self._send_lock = threading.Lock()
        self._req_lock = threading.Lock()
        self._next_req_id = 10
        self._next_sub_key = 1
        self._pending: dict[int, tuple[threading.Event, list[Any]]] = {}
        self._subscriptions: dict[int, Callable[[str, dict[str, Any]], None]] = {}
        self.connected = False
        self._closed = False

    def connect(self, timeout: float = 5.0):
        s = socket.create_connection((self.host, self.port), timeout=timeout)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
        handshake = (
            f"GET /api HTTP/1.1\r\n"
            f"Host: {self.host}:{self.port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {ws_key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        ).encode("ascii")
        s.sendall(handshake)

        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = s.recv(4096)
            if not chunk:
                s.close()
                raise QobuzError("Roon cerró la conexión durante el saludo WebSocket")
            buf += chunk
        header_part, leftover = buf.split(b"\r\n\r\n", 1)
        first_line = header_part.splitlines()[0].decode("ascii", errors="replace")
        if "101" not in first_line:
            s.close()
            raise QobuzError(f"Respuesta inesperada de Roon WebSocket: {first_line}")

        s.settimeout(None)
        self._sock = s
        self.connected = True
        threading.Thread(
            target=self._reader_loop,
            args=(leftover,),
            daemon=True,
            name="roon-moo-ws",
        ).start()

    def close(self):
        self._closed = True
        self.connected = False
        s = self._sock
        self._sock = None
        if s:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                s.close()
            except OSError:
                pass
        with self._req_lock:
            for ev, _ in self._pending.values():
                ev.set()
            self._pending.clear()

    def _send_ws_frame(self, payload: bytes, opcode: int = 0x2):
        mask = os.urandom(4)
        plen = len(payload)
        header = bytearray([0x80 | (opcode & 0x0F)])
        if plen < 126:
            header.append(0x80 | plen)
        elif plen < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack(">H", plen))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack(">Q", plen))
        header.extend(mask)

        # Enmascarado rápido XOR de 4 bytes
        masked = bytearray(payload)
        m0, m1, m2, m3 = mask
        for i in range(0, plen - 3, 4):
            masked[i] ^= m0
            masked[i + 1] ^= m1
            masked[i + 2] ^= m2
            masked[i + 3] ^= m3
        for i in range(plen - (plen % 4), plen):
            masked[i] ^= mask[i & 3]

        with self._send_lock:
            if not self._sock:
                raise QobuzError("WebSocket de Roon desconectado")
            self._sock.sendall(header + masked)

    def send_moo_request(self, command: str, body: dict[str, Any] | None = None) -> int:
        with self._req_lock:
            req_id = self._next_req_id
            self._next_req_id += 1
        if body is None:
            raw = f"MOO/1 REQUEST {command}\nRequest-Id: {req_id}\n\n".encode("utf-8")
        else:
            body_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
            hdr = (
                f"MOO/1 REQUEST {command}\n"
                f"Request-Id: {req_id}\n"
                f"Content-Length: {len(body_bytes)}\n"
                f"Content-Type: application/json\n\n"
            ).encode("utf-8")
            raw = hdr + body_bytes
        self._send_ws_frame(raw, opcode=0x2)
        return req_id

    def send_moo_complete(self, req_id: int, name: str = "Success", body: dict[str, Any] | None = None):
        if body is None:
            raw = f"MOO/1 COMPLETE {name}\nRequest-Id: {req_id}\n\n".encode("utf-8")
        else:
            body_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
            raw = (
                f"MOO/1 COMPLETE {name}\n"
                f"Request-Id: {req_id}\n"
                f"Content-Length: {len(body_bytes)}\n"
                f"Content-Type: application/json\n\n"
            ).encode("utf-8") + body_bytes
        try:
            self._send_ws_frame(raw, opcode=0x2)
        except Exception:
            pass

    def request(self, command: str, body: dict[str, Any] | None = None, timeout: float = 8.0) -> tuple[str, dict[str, Any]]:
        ev = threading.Event()
        slot: list[Any] = ["Timeout", {}]
        with self._req_lock:
            req_id = self._next_req_id
            self._next_req_id += 1
            self._pending[req_id] = (ev, slot)

        try:
            if body is None:
                raw = f"MOO/1 REQUEST {command}\nRequest-Id: {req_id}\n\n".encode("utf-8")
            else:
                body_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
                raw = (
                    f"MOO/1 REQUEST {command}\n"
                    f"Request-Id: {req_id}\n"
                    f"Content-Length: {len(body_bytes)}\n"
                    f"Content-Type: application/json\n\n"
                ).encode("utf-8") + body_bytes
            self._send_ws_frame(raw, opcode=0x2)
            ev.wait(timeout=timeout)
            return slot[0], slot[1]
        finally:
            with self._req_lock:
                self._pending.pop(req_id, None)

    def subscribe(
        self,
        service: str,
        endpoint: str,
        callback: Callable[[str, dict[str, Any]], None],
        extra: dict[str, Any] | None = None,
    ):
        with self._req_lock:
            sub_key = self._next_sub_key
            self._next_sub_key += 1
            req_id = self._next_req_id
            self._next_req_id += 1
            self._subscriptions[req_id] = callback
        payload: dict[str, Any] = {"subscription_key": str(sub_key)}
        if extra:
            payload.update(extra)
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        raw = (
            f"MOO/1 REQUEST {service}/subscribe_{endpoint}\n"
            f"Request-Id: {req_id}\n"
            f"Content-Length: {len(body_bytes)}\n"
            f"Content-Type: application/json\n\n"
        ).encode("utf-8") + body_bytes
        self._send_ws_frame(raw, opcode=0x2)

    def _reader_loop(self, initial: bytes):
        buf = bytearray(initial)

        def read_exact(n: int) -> bytes:
            while len(buf) < n:
                s = self._sock
                if not s or self._closed:
                    raise EOFError
                chunk = s.recv(65536)
                if not chunk:
                    raise EOFError
                buf.extend(chunk)
            out = bytes(buf[:n])
            del buf[:n]
            return out

        msg_fragments = bytearray()
        try:
            while not self._closed:
                hdr = read_exact(2)
                fin = bool(hdr[0] & 0x80)
                opcode = hdr[0] & 0x0F
                masked = bool(hdr[1] & 0x80)
                plen = hdr[1] & 0x7F
                if plen == 126:
                    plen = struct.unpack(">H", read_exact(2))[0]
                elif plen == 127:
                    plen = struct.unpack(">Q", read_exact(8))[0]
                mask_key = read_exact(4) if masked else b""
                data = bytearray(read_exact(plen)) if plen else bytearray()
                if masked:
                    for i in range(plen):
                        data[i] ^= mask_key[i & 3]

                if opcode == 0x8:  # Close
                    break
                if opcode == 0x9:  # Ping -> Pong
                    try:
                        self._send_ws_frame(bytes(data), opcode=0xA)
                    except Exception:
                        pass
                    continue
                if opcode == 0xA:  # Pong
                    continue

                if opcode in (0x1, 0x2):
                    msg_fragments = bytearray(data)
                elif opcode == 0x0:
                    msg_fragments.extend(data)

                if fin and msg_fragments:
                    raw_msg = bytes(msg_fragments)
                    msg_fragments.clear()
                    self._handle_moo_message(raw_msg)
        except Exception as e:
            if not self._closed:
                log.debug("Lector WebSocket de Roon finalizado: %s", e)
        finally:
            was_open = self.connected and not self._closed
            self.connected = False
            with self._req_lock:
                for ev, _ in self._pending.values():
                    ev.set()
            if was_open:
                self._on_disconnected()

    def _handle_moo_message(self, raw: bytes):
        if b"\n\n" in raw:
            hdr_bytes, body_bytes = raw.split(b"\n\n", 1)
        else:
            hdr_bytes, body_bytes = raw, b""

        hdr_lines = hdr_bytes.decode("utf-8", errors="replace").splitlines()
        if not hdr_lines:
            return
        first = hdr_lines[0].strip()  # Ej: "MOO/1 COMPLETE Success" o "MOO/1 REQUEST com.roonlabs.ping:1/ping"
        parts = first.split(" ", 2)
        verb = parts[1] if len(parts) > 1 else ""
        name = parts[2] if len(parts) > 2 else ""

        req_id: int | None = None
        for line in hdr_lines[1:]:
            if line.startswith("Request-Id:"):
                try:
                    req_id = int(line.split(":", 1)[1].strip())
                except ValueError:
                    pass

        parsed_body: dict[str, Any] = {}
        if body_bytes:
            try:
                parsed_body = json.loads(body_bytes.decode("utf-8", errors="replace"))
            except Exception:
                parsed_body = {}

        if verb == "REQUEST":
            if SVC_PING in name and req_id is not None:
                self.send_moo_complete(req_id, "Success")
            return

        if name == "Registered" and parsed_body.get("token"):
            self._on_registered(parsed_body)
            if req_id is not None:
                with self._req_lock:
                    entry = self._pending.get(req_id)
                if entry:
                    entry[1][0] = name
                    entry[1][1] = parsed_body
                    entry[0].set()
            return

        if req_id is not None:
            with self._req_lock:
                sub_cb = self._subscriptions.get(req_id)
                pend = self._pending.get(req_id)
            if sub_cb is not None:
                try:
                    sub_cb(name, parsed_body)
                except Exception as e:
                    log.warning("Error en suscripción Roon (%s): %s", name, e)
                return
            if pend is not None:
                pend[1][0] = name
                pend[1][1] = parsed_body
                pend[0].set()


# =============================================================================
# 3. Puente de Audio Bit-Perfect Roon Bridge (SlimProto + Servidor HTTP Local)
# =============================================================================
@dataclass
class SlimStreamSession:
    seq: int
    sock: socket.socket
    initial_data: bytes
    ext: str  # "flac", "wav", "mp3"
    mime_type: str
    sample_rate: int
    bits_per_sample: int
    channels: int
    is_raw_pcm: bool
    big_endian: bool
    bytes_per_sample: int
    url: str = ""
    started: bool = False
    cancelled: bool = False


def _make_streaming_wav_header(sample_rate: int, bits_per_sample: int, channels: int) -> bytes:
    data_size = 0x7FFFF000
    byte_rate = sample_rate * channels * (bits_per_sample // 8)
    block_align = channels * (bits_per_sample // 8)
    return struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        min(0xFFFFFFFF, data_size + 36),
        b"WAVE",
        b"fmt ",
        16,
        1,  # WAVE_FORMAT_PCM
        channels,
        sample_rate,
        byte_rate,
        block_align,
        bits_per_sample,
        b"data",
        data_size,
    )


def _swap_pcm_be_to_le(data: bytes | bytearray, bps: int) -> bytes:
    """Convierte muestras PCM enteras Big-Endian a Little-Endian sin alterar ni un solo bit."""
    n = len(data)
    if n == 0:
        return b""
    out = bytearray(n)
    mv = memoryview(data)
    if bps == 2:
        out[0::2] = mv[1::2]
        out[1::2] = mv[0::2]
    elif bps == 3:
        out[0::3] = mv[2::3]
        out[1::3] = mv[1::3]
        out[2::3] = mv[0::3]
    elif bps == 4:
        out[0::4] = mv[3::4]
        out[1::4] = mv[2::4]
        out[2::4] = mv[1::4]
        out[3::4] = mv[0::4]
    else:
        return bytes(data)
    return bytes(out)


def _parse_flac_streaminfo(data: bytes) -> tuple[int, int, int] | None:
    """Extrae (sample_rate, bits_per_sample, channels) de la cabecera nativa fLaC STREAMINFO."""
    if len(data) < 26 or data[:4] != b"fLaC":
        return None
    # Bytes 18..26 contienen: 20b sample_rate | 3b (ch-1) | 5b (bps-1) | 36b total_samples
    val = int.from_bytes(data[18:26], "big")
    sr = (val >> 44) & 0xFFFFF
    ch = ((val >> 41) & 0x07) + 1
    bps = ((val >> 36) & 0x1F) + 1
    if sr > 0 and bps > 0:
        return sr, bps, ch
    return None


class _ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class RoonSlimBridge:
    """
    Receptor SlimProto (puerto TCP 3483) compatible con el soporte Squeezebox nativo de Roon Server.
    Recibe FLAC o LPCM sin pérdidas hasta 24-bit / 192 kHz y lo sirve por HTTP local al AudioEngine.
    """

    def __init__(
        self,
        mac_bytes: bytes,
        uuid_bytes: bytes,
        player_name: str = "MyFlac",
        on_stream_ready: Callable[[SlimStreamSession, bool], None] | None = None,
        on_pause: Callable[[], None] | None = None,
        on_resume: Callable[[], None] | None = None,
        on_stop: Callable[[], None] | None = None,
        on_name_changed: Callable[[str], None] | None = None,
        on_status_changed: Callable[[bool], None] | None = None,
        position_getter: Callable[[], float] | None = None,
    ):
        self.mac = mac_bytes
        self.uuid = uuid_bytes
        self.player_name = player_name
        self.on_stream_ready = on_stream_ready
        self.on_pause = on_pause
        self.on_resume = on_resume
        self.on_stop = on_stop
        self.on_name_changed = on_name_changed
        self.on_status_changed = on_status_changed
        self.position_getter = position_getter

        self.host = ""
        self.port = SLIMPROTO_PORT
        self.connected = False

        self._running = False
        self._sock: socket.socket | None = None
        self._send_lock = threading.Lock()
        self._sessions_lock = threading.Lock()
        self._sessions: dict[int, SlimStreamSession] = {}
        self._seq = 0
        self._bytes_received = 0
        self._start_monotonic = time.monotonic()
        self._was_flushed = True
        self._cont_event = threading.Event()
        self._next_track_event = threading.Event()
        self._codc_override: tuple[int, int, int, int, int] | None = None
        self._stop_timer: threading.Timer | None = None

        self._httpd: _ThreadingHTTPServer | None = None
        self.http_port = 0
        self._start_http_server()

    def _start_http_server(self):
        bridge = self

        class StreamHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_GET(self):
                m = re.match(r"^/roon/(\d+)\.", self.path)
                if not m:
                    self.send_error(404)
                    return
                seq = int(m.group(1))
                with bridge._sessions_lock:
                    sess = bridge._sessions.get(seq)
                if not sess or sess.cancelled:
                    self.send_error(404)
                    return

                self.send_response(200)
                self.send_header("Content-Type", sess.mime_type)
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()

                try:
                    if not sess.started:
                        sess.started = True
                        bridge._send_stat(b"STMs", 0)

                    carry = bytearray()
                    frame_align = max(1, sess.bytes_per_sample * sess.channels) if sess.is_raw_pcm else 1

                    if sess.is_raw_pcm:
                        self.wfile.write(_make_streaming_wav_header(sess.sample_rate, sess.bits_per_sample, sess.channels))

                    if sess.initial_data:
                        if sess.is_raw_pcm:
                            carry.extend(sess.initial_data)
                            aligned = (len(carry) // frame_align) * frame_align
                            if aligned > 0:
                                chunk = bytes(carry[:aligned])
                                del carry[:aligned]
                                if sess.big_endian:
                                    chunk = _swap_pcm_be_to_le(chunk, sess.bytes_per_sample)
                                self.wfile.write(chunk)
                        else:
                            self.wfile.write(sess.initial_data)
                        self.wfile.flush()

                    sess.sock.settimeout(15.0)
                    hit_eof = False
                    while not sess.cancelled and bridge._running:
                        try:
                            data = sess.sock.recv(32768)
                        except socket.timeout:
                            continue
                        except OSError:
                            break
                        if not data:
                            hit_eof = True
                            break
                        bridge._bytes_received += len(data)
                        if sess.is_raw_pcm:
                            carry.extend(data)
                            aligned = (len(carry) // frame_align) * frame_align
                            if aligned <= 0:
                                continue
                            out_bytes = bytes(carry[:aligned])
                            del carry[:aligned]
                            if sess.big_endian:
                                out_bytes = _swap_pcm_be_to_le(out_bytes, sess.bytes_per_sample)
                            self.wfile.write(out_bytes)
                        else:
                            self.wfile.write(data)

                    self.wfile.flush()
                    if hit_eof and not sess.cancelled:
                        bridge._on_upstream_eof(seq)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    try:
                        sess.sock.close()
                    except OSError:
                        pass
                    with bridge._sessions_lock:
                        bridge._sessions.pop(seq, None)

        self._httpd = _ThreadingHTTPServer(("127.0.0.1", 0), StreamHandler)
        self.http_port = self._httpd.server_address[1]
        threading.Thread(target=self._httpd.serve_forever, daemon=True, name="roon-http-proxy").start()

    def start(self, host: str, port: int = SLIMPROTO_PORT):
        if self._running and self.host == host and self.port == port:
            return
        self.stop()
        self.host = host
        self.port = port
        self._running = True
        threading.Thread(target=self._run_loop, daemon=True, name="roon-slimproto").start()

    def stop(self):
        self._running = False
        self._cancel_stop_timer()
        s = self._sock
        self._sock = None
        if s:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                s.close()
            except OSError:
                pass
        self._close_all_sessions()
        if self.connected:
            self.connected = False
            if self.on_status_changed:
                self.on_status_changed(False)

    def shutdown(self):
        self.stop()
        if self._httpd:
            try:
                self._httpd.shutdown()
            except Exception:
                pass
            self._httpd = None

    def _close_all_sessions(self):
        with self._sessions_lock:
            sessions = list(self._sessions.values())
            self._sessions.clear()
        for sess in sessions:
            sess.cancelled = True
            try:
                sess.sock.close()
            except OSError:
                pass

    def _cancel_stop_timer(self):
        t = self._stop_timer
        self._stop_timer = None
        if t:
            t.cancel()

    def _jiffies_ms(self) -> int:
        return int((time.monotonic() - self._start_monotonic) * 1000) & 0xFFFFFFFF

    def _elapsed_ms(self) -> int:
        if self.position_getter:
            try:
                pos = max(0.0, float(self.position_getter()))
                return int(pos * 1000)
            except Exception:
                pass
        return 0

    def _send_packet(self, opcode: bytes, payload: bytes):
        pkt = opcode + struct.pack(">I", len(payload)) + payload
        with self._send_lock:
            s = self._sock
            if not s:
                return
            try:
                s.sendall(pkt)
            except OSError as e:
                log.debug("Error enviando paquete SlimProto %s: %s", opcode, e)

    def _send_helo(self, reconnect: bool):
        caps = (
            f"Model=squeezelite,AccuratePlayPoints=1,HasDigitalOut=1,"
            f"ModelName=MyFlac Bridge,MaxSampleRate=192000,flc,pcm,wav,aif"
        ).encode("utf-8")
        wlan = 0x4000 if reconnect else 0x0000
        rx_h = (self._bytes_received >> 32) & 0xFFFFFFFF
        rx_l = self._bytes_received & 0xFFFFFFFF
        fixed = struct.pack(
            ">BB6s16sHII2s",
            12,  # SqueezePlay / Squeezelite
            0,
            self.mac,
            self.uuid,
            wlan,
            rx_h,
            rx_l,
            b"ES",
        )
        self._send_packet(b"HELO", fixed + caps)
        self._send_setd_name(self.player_name)

    def _send_setd_name(self, name: str):
        name_bytes = name.encode("utf-8")[:63] + b"\x00"
        self._send_packet(b"SETD", b"\x00" + name_bytes)

    def _send_stat(self, event: bytes, server_timestamp: int = 0):
        ms = self._elapsed_ms()
        secs = ms // 1000
        rx_h = (self._bytes_received >> 32) & 0xFFFFFFFF
        rx_l = self._bytes_received & 0xFFFFFFFF
        buf_size = 2 * 1024 * 1024
        out_size = 1 * 1024 * 1024
        payload = struct.pack(
            ">4sBBBIIIIHIIIIHIIH",
            event,
            0,
            0,
            0,
            buf_size,
            buf_size // 2,
            rx_h,
            rx_l,
            0xFFFF,
            self._jiffies_ms(),
            out_size,
            out_size // 2,
            secs,
            0,
            ms,
            server_timestamp & 0xFFFFFFFF,
            0,
        )
        self._send_packet(b"STAT", payload)

    def _send_dsco(self, reason: int = 0):
        self._send_packet(b"DSCO", struct.pack(">B", reason & 0xFF))

    def _send_resp(self, headers_bytes: bytes):
        self._send_packet(b"RESP", headers_bytes)

    def _on_upstream_eof(self, seq: int):
        """Fin natural del stream HTTP de Roon: pide la siguiente pista para transición gapless."""
        log.debug("EOF recibido en stream Roon #%d -> enviando DSCO + STMd", seq)
        self._next_track_event.clear()
        self._send_dsco(0)
        self._send_stat(b"STMd", 0)
        # Espera breve (~350 ms) para que Roon envíe el 'strm s' del siguiente tema antes de que
        # GStreamer dispare about-to-finish
        self._next_track_event.wait(timeout=0.35)

    def notify_track_ended(self):
        """Notifica a Roon que el buffer de salida terminó de reproducirse (STMu)."""
        self._send_stat(b"STMu", 0)

    def _run_loop(self):
        reconnect = False
        while self._running and self.host:
            try:
                log.info("Conectando receptor Roon Bridge (SlimProto) a %s:%d...", self.host, self.port)
                s = socket.create_connection((self.host, self.port), timeout=5.0)
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self._sock = s
                self.connected = True
                if self.on_status_changed:
                    self.on_status_changed(True)
                self._send_helo(reconnect)
                reconnect = True
                self._read_packets(s)
            except Exception as e:
                if self._running:
                    log.debug("Conexión SlimProto cerrada o no disponible (%s:%d): %s", self.host, self.port, e)
            finally:
                if self.connected:
                    self.connected = False
                    if self.on_status_changed:
                        self.on_status_changed(False)
                s = self._sock
                self._sock = None
                if s:
                    try:
                        s.close()
                    except OSError:
                        pass
            if self._running:
                time.sleep(3.0)

    def _read_packets(self, s: socket.socket):
        last_heartbeat = time.monotonic()
        buf = bytearray()

        while self._running:
            rlist, _, _ = select.select([s], [], [], 1.0)
            if rlist:
                chunk = s.recv(8192)
                if not chunk:
                    raise EOFError("Servidor SlimProto cerró el socket")
                buf.extend(chunk)
                while len(buf) >= 2:
                    pkt_len = (buf[0] << 8) | buf[1]
                    if len(buf) < 2 + pkt_len:
                        break
                    pkt = bytes(buf[2 : 2 + pkt_len])
                    del buf[: 2 + pkt_len]
                    self._handle_packet(pkt)

            now = time.monotonic()
            if now - last_heartbeat >= 1.0:
                last_heartbeat = now
                with self._sessions_lock:
                    has_active = any(sess.started and not sess.cancelled for sess in self._sessions.values())
                if has_active:
                    self._send_stat(b"STMt", 0)

    def _handle_packet(self, pkt: bytes):
        if len(pkt) < 4:
            return
        opcode = pkt[:4]
        if opcode == b"strm":
            self._handle_strm(pkt)
        elif opcode == b"cont":
            self._cont_event.set()
        elif opcode == b"codc" and len(pkt) >= 9:
            self._codc_override = (pkt[4], pkt[5], pkt[6], pkt[7], pkt[8])
            self._cont_event.set()
        elif opcode == b"setd" and len(pkt) >= 5:
            setd_id = pkt[4]
            if setd_id == 0:
                if len(pkt) == 5:
                    self._send_setd_name(self.player_name)
                elif len(pkt) > 5:
                    new_name = pkt[5:].rstrip(b"\x00").decode("utf-8", errors="replace").strip()
                    if new_name:
                        log.info("Roon actualizó el nombre del endpoint a: '%s'", new_name)
                        self.player_name = new_name
                        self._send_setd_name(new_name)
                        if self.on_name_changed:
                            self.on_name_changed(new_name)
        elif opcode in (b"audg", b"aude", b"vers", b"serv"):
            pass

    def _handle_strm(self, pkt: bytes):
        if len(pkt) < 28:
            return
        cmd = chr(pkt[4])
        replay_gain_ts = struct.unpack(">I", pkt[18:22])[0]

        if cmd == "t":
            self._send_stat(b"STMt", replay_gain_ts)
            return

        if cmd in ("q", "f"):
            self._was_flushed = True
            self._close_all_sessions()
            self._send_stat(b"STMf", 0)
            if cmd == "q" and self.on_stop:
                self._cancel_stop_timer()
                self._stop_timer = threading.Timer(0.28, self.on_stop)
                self._stop_timer.daemon = True
                self._stop_timer.start()
            return

        if cmd == "p":
            if replay_gain_ts == 0:
                self._send_stat(b"STMp", 0)
                if self.on_pause:
                    self.on_pause()
            return

        if cmd == "u":
            self._send_stat(b"STMr", 0)
            if self.on_resume:
                self.on_resume()
            return

        if cmd == "s":
            self._cancel_stop_timer()
            was_flushed = self._was_flushed
            self._was_flushed = False
            autostart = chr(pkt[5])
            fmt = pkt[6]
            p_size = pkt[7]
            p_rate = pkt[8]
            p_chan = pkt[9]
            p_end = pkt[10]
            srv_port = struct.unpack(">H", pkt[22:24])[0]
            srv_ip_raw = pkt[24:28]
            srv_ip = socket.inet_ntoa(srv_ip_raw) if srv_ip_raw != b"\x00\x00\x00\x00" else self.host
            http_req = pkt[28:]

            if was_flushed:
                self._close_all_sessions()
            self._send_stat(b"STMf", 0)
            self._seq += 1
            seq = self._seq
            self._cont_event.clear()
            self._codc_override = None

            threading.Thread(
                target=self._open_stream_worker,
                args=(seq, srv_ip, srv_port, http_req, autostart, fmt, p_size, p_rate, p_chan, p_end, not was_flushed),
                daemon=True,
                name=f"roon-stream-{seq}",
            ).start()

    def _open_stream_worker(
        self,
        seq: int,
        srv_ip: str,
        srv_port: int,
        http_req: bytes,
        autostart: str,
        fmt: int,
        p_size: int,
        p_rate: int,
        p_chan: int,
        p_end: int,
        gapless: bool,
    ):
        try:
            up_sock = socket.create_connection((srv_ip, srv_port), timeout=8.0)
            up_sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            up_sock.sendall(http_req)
            self._send_stat(b"STMc", 0)

            hdr_buf = bytearray()
            while b"\r\n\r\n" not in hdr_buf:
                chunk = up_sock.recv(4096)
                if not chunk:
                    up_sock.close()
                    self._send_dsco(2)
                    return
                hdr_buf.extend(chunk)
                if len(hdr_buf) > 16384:
                    break

            if b"\r\n\r\n" in hdr_buf:
                idx = hdr_buf.index(b"\r\n\r\n") + 4
                resp_headers = bytes(hdr_buf[:idx])
                initial_body = bytearray(hdr_buf[idx:])
            else:
                resp_headers = bytes(hdr_buf)
                initial_body = bytearray()

            self._send_resp(resp_headers)

            if autostart in ("2", "3"):
                self._cont_event.wait(timeout=2.0)
                if self._codc_override:
                    fmt, p_size, p_rate, p_chan, p_end = self._codc_override

            # Leer los primeros 44 bytes de audio para identificar formato exacto y frecuencia nativa
            up_sock.settimeout(4.0)
            while len(initial_body) < 44:
                try:
                    more = up_sock.recv(4096)
                except socket.timeout:
                    break
                if not more:
                    break
                initial_body.extend(more)
            self._bytes_received += len(initial_body)

            # Determinar códec y parámetros exactos
            sample_rate = 44100
            if p_rate != ord("?") and 0 <= (p_rate - ord("0")) < len(SLIM_SAMPLE_RATES):
                sr_candidate = SLIM_SAMPLE_RATES[p_rate - ord("0")]
                if sr_candidate > 0:
                    sample_rate = sr_candidate

            bytes_per_sample = 2
            if p_size != ord("?") and ord("0") <= p_size <= ord("3"):
                bytes_per_sample = (p_size - ord("0")) + 1
            bits_per_sample = bytes_per_sample * 8

            channels = 2
            if p_chan != ord("?") and ord("1") <= p_chan <= ord("8"):
                channels = p_chan - ord("0")

            big_endian = (p_end == ord("0"))

            head_bytes = bytes(initial_body)
            if head_bytes.startswith(b"fLaC"):
                is_raw_pcm = False
                ext = "flac"
                mime_type = "audio/flac"
                flac_info = _parse_flac_streaminfo(head_bytes)
                if flac_info:
                    sample_rate, bits_per_sample, channels = flac_info
            elif head_bytes.startswith(b"RIFF") and head_bytes[8:12] == b"WAVE":
                is_raw_pcm = False
                ext = "wav"
                mime_type = "audio/wav"
                if len(head_bytes) >= 36 and head_bytes[12:16] == b"fmt ":
                    channels = int.from_bytes(head_bytes[22:24], "little") or channels
                    sample_rate = int.from_bytes(head_bytes[24:28], "little") or sample_rate
                    bits_per_sample = int.from_bytes(head_bytes[34:36], "little") or bits_per_sample
            elif fmt == ord("f"):
                is_raw_pcm = False
                ext = "flac"
                mime_type = "audio/flac"
            elif fmt == ord("m"):
                is_raw_pcm = False
                ext = "mp3"
                mime_type = "audio/mpeg"
            else:
                # LPCM crudo enviado por Roon Server -> envolver en WAV Bit-Perfect sin pérdidas
                is_raw_pcm = True
                ext = "wav"
                mime_type = "audio/wav"

            sess = SlimStreamSession(
                seq=seq,
                sock=up_sock,
                initial_data=head_bytes,
                ext=ext,
                mime_type=mime_type,
                sample_rate=sample_rate,
                bits_per_sample=bits_per_sample,
                channels=channels,
                is_raw_pcm=is_raw_pcm,
                big_endian=big_endian,
                bytes_per_sample=bytes_per_sample,
                url=f"http://127.0.0.1:{self.http_port}/roon/{seq}.{ext}",
            )
            with self._sessions_lock:
                self._sessions[seq] = sess

            log.info(
                "Stream Roon Bridge #%d listo: %s %d-bit / %d Hz (%d ch, gapless=%s)",
                seq,
                ext.upper(),
                bits_per_sample,
                sample_rate,
                channels,
                gapless,
            )
            if self.on_stream_ready:
                self.on_stream_ready(sess, gapless)
            self._next_track_event.set()
        except Exception as e:
            log.error("Error abriendo stream de audio Roon #%d: %s", seq, e)
            self._send_dsco(2)
            self._next_track_event.set()


# =============================================================================
# 4. Cliente unificado RoonClient (Catálogo para RoonView + Control Bridge)
# =============================================================================
class RoonClient:
    """Cliente integral de Roon Server para MyFlac (exploración de biblioteca y Roon Bridge)."""

    def __init__(self):
        self.host = ""
        self.port = 9330
        self.slimproto_port = SLIMPROTO_PORT
        self.token = ""
        self.core_id = ""
        self.core_name = ""
        self.player_name = "MyFlac"
        self.preferred_zone_id = ""
        self.mac_hex = ""
        self.uuid_hex = ""

        self.user_display_name = ""
        self.user_email = ""
        self.subscription_label = "Roon Bridge · 24/192"
        self.last_error = ""
        self.release_types = ("album",)

        self._lock = threading.Lock()
        self._browse_lock = threading.Lock()
        # Cada orden de reproducción nueva invalida la anterior (p. ej. las pistas que aún se
        # estaban añadiendo con «Add Next» al reproducir un disco desde una canción)
        self._play_generation = 0
        self._ws: _MooWebSocket | None = None
        self._reconnecting = False
        self._stopping = False

        self.zones: dict[str, dict[str, Any]] = {}
        self.outputs: dict[str, dict[str, Any]] = {}
        self._status_listeners: list[Callable[[], None]] = []

        # Callbacks hacia MainWindow para el motor de audio
        self.on_bridge_track: Callable[[AudioTrack, bool], None] | None = None
        self.on_bridge_metadata: Callable[[dict[str, Any]], None] | None = None
        self.on_bridge_pause: Callable[[], None] | None = None
        self.on_bridge_resume: Callable[[], None] | None = None
        self.on_bridge_stop: Callable[[], None] | None = None
        self.engine_stream_position_cb: Callable[[], float] | None = None

        self._active_roon_track: AudioTrack | None = None
        self._pending_seek_offset: float = 0.0
        self._search_albums_cache: dict[str, tuple[float, list[QobuzAlbum]]] = {}
        self._artist_years_cache: dict[str, dict[str, str]] = {}

        self._load_config()
        self._ensure_identity()

        self.bridge = RoonSlimBridge(
            mac_bytes=bytes.fromhex(self.mac_hex),
            uuid_bytes=bytes.fromhex(self.uuid_hex),
            player_name=self.player_name,
            on_stream_ready=self._on_slim_stream_ready,
            on_pause=self._on_slim_pause,
            on_resume=self._on_slim_resume,
            on_stop=self._on_slim_stop,
            on_name_changed=self._on_slim_name_changed,
            on_status_changed=lambda _ok: self._notify_status(),
            position_getter=lambda: self.engine_stream_position_cb() if self.engine_stream_position_cb else 0.0,
        )

        # Si ya había un servidor configurado (o se autodescubre en segundo plano), conectar automáticamente
        threading.Thread(target=self._auto_start_worker, daemon=True, name="roon-autostart").start()

    def _ensure_identity(self):
        changed = False
        if len(self.mac_hex) != 12:
            # MAC localmente administrada estable (02:4d:79:xx:xx:xx -> "My...")
            rand = os.urandom(3)
            self.mac_hex = f"024d79{rand.hex()}"
            changed = True
        if len(self.uuid_hex) != 32:
            self.uuid_hex = uuid.uuid4().hex
            changed = True
        if changed:
            self._save_config()

    def _load_config(self):
        if not CONFIG_PATH.is_file():
            return
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            self.host = data.get("host", "")
            self.port = int(data.get("port", 9330))
            self.slimproto_port = int(data.get("slimproto_port", SLIMPROTO_PORT))
            self.token = data.get("token", "")
            self.core_id = data.get("core_id", "")
            self.core_name = data.get("core_name", "")
            self.player_name = data.get("player_name") or "MyFlac"
            self.preferred_zone_id = data.get("preferred_zone_id", "")
            self.mac_hex = data.get("mac_hex", "")
            self.uuid_hex = data.get("uuid_hex", "")
            if self.core_name:
                self.user_display_name = self.core_name
                self.user_email = f"{self.host}:{self.port}"
            log.info("Configuración de Roon cargada (servidor: %s, autorizado: %s)", self.host or "ninguno", bool(self.token))
        except Exception as e:
            log.warning("No se pudo cargar la configuración de Roon: %s", e)

    def _save_config(self):
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "host": self.host,
            "port": self.port,
            "slimproto_port": self.slimproto_port,
            "token": self.token,
            "core_id": self.core_id,
            "core_name": self.core_name,
            "player_name": self.player_name,
            "preferred_zone_id": self.preferred_zone_id,
            "mac_hex": self.mac_hex,
            "uuid_hex": self.uuid_hex,
        }
        try:
            tmp = f"{CONFIG_PATH}.tmp.{os.getpid()}"
            Path(tmp).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, CONFIG_PATH)
        except Exception as e:
            log.error("Error guardando configuración de Roon: %s", e)

    def add_status_listener(self, cb: Callable[[], None]):
        if cb not in self._status_listeners:
            self._status_listeners.append(cb)

    def _notify_status(self):
        for cb in list(self._status_listeners):
            GLib.idle_add(lambda fn=cb: (fn(), False)[1])

    @property
    def is_logged_in(self) -> bool:
        return bool(self.token and self._ws and self._ws.connected)

    @property
    def is_waiting_authorization(self) -> bool:
        return bool(self._ws and self._ws.connected and not self.token)

    @property
    def is_bridge_connected(self) -> bool:
        return bool(self.bridge and self.bridge.connected)

    def _auto_start_worker(self):
        if self.host and self.token:
            try:
                self.connect_to_server(self.host, self.port)
            except Exception as e:
                log.debug("Reconexión inicial con Roon Core no completada: %s", e)

    def connect_to_server(self, host: str, port: int = 9330):
        """Conecta tanto el canal de control MOO/1 como el receptor de audio SlimProto al Roon Core."""
        host = host.strip()
        if not host:
            raise QobuzError("Indica la dirección IP del servidor Roon")

        if self._ws:
            self._ws.close()
            self._ws = None

        self.host = host
        self.port = int(port or 9330)
        self.user_email = f"{self.host}:{self.port}"
        self._stopping = False
        self._save_config()

        ws = _MooWebSocket(
            host=self.host,
            port=self.port,
            on_registered=self._on_core_registered,
            on_disconnected=self._on_ws_disconnected,
        )
        ws.connect(timeout=5.0)
        self._ws = ws

        reg_payload: dict[str, Any] = {
            "extension_id": EXTENSION_ID,
            "display_name": "MyFlac Hi-Res Player & Bridge",
            "display_version": __version__,
            "publisher": "Miguel Angel Esteban",
            "email": "maestebanc@gmail.com",
            "website": "https://maestebanc.github.io/MyFlac/",
            "required_services": [SVC_TRANSPORT, SVC_BROWSE],
            "optional_services": [],
            "provided_services": [SVC_PING],
        }
        if self.token:
            reg_payload["token"] = self.token

        ws.send_moo_request(f"{SVC_REGISTRY}/register", reg_payload)
        self.bridge.start(self.host, self.slimproto_port)
        self._notify_status()

    def logout(self):
        """Desconecta el servidor Roon y limpia el token guardado."""
        self._stopping = True
        if self._ws:
            self._ws.close()
            self._ws = None
        self.bridge.stop()
        self.token = ""
        self.core_id = ""
        self.core_name = ""
        self.user_display_name = ""
        self.zones.clear()
        self.outputs.clear()
        self._save_config()
        self._notify_status()

    def shutdown(self):
        self._stopping = True
        if self._ws:
            self._ws.close()
            self._ws = None
        self.bridge.shutdown()

    def _on_core_registered(self, info: dict[str, Any]):
        self.token = info.get("token") or self.token
        self.core_id = info.get("core_id") or self.core_id
        self.core_name = info.get("display_name") or self.core_name or "Roon Server"
        self.user_display_name = self.core_name
        self.user_email = f"{self.host}:{self.port}"
        self._save_config()
        log.info("Registrado y autorizado en Roon Server '%s' (%s:%d)", self.core_name, self.host, self.port)

        ws = self._ws
        if ws and ws.connected:
            ws.subscribe(SVC_TRANSPORT, "zones", self._on_zones_event)
            ws.subscribe(SVC_TRANSPORT, "outputs", self._on_outputs_event)
        self._notify_status()

    def _on_ws_disconnected(self):
        self._notify_status()
        if self._stopping or self._reconnecting or not self.host:
            return
        self._reconnecting = True

        def retry_worker():
            try:
                while not self._stopping and self.host:
                    time.sleep(5.0)
                    if self._stopping:
                        break
                    try:
                        self.connect_to_server(self.host, self.port)
                        break
                    except Exception:
                        continue
            finally:
                self._reconnecting = False

        threading.Thread(target=retry_worker, daemon=True, name="roon-ws-reconnect").start()

    # -------------------------------------------------------------------------
    # Seguimiento en tiempo real de zonas y metadatos de Roon
    # -------------------------------------------------------------------------
    def _on_outputs_event(self, _name: str, body: dict[str, Any]):
        if not body:
            return
        with self._lock:
            for key in ("outputs", "outputs_added", "outputs_changed"):
                for out in body.get(key) or []:
                    oid = out.get("output_id")
                    if oid:
                        self.outputs.setdefault(oid, {}).update(out)
            for oid in body.get("outputs_removed") or []:
                self.outputs.pop(oid, None)
        self._notify_status()

    def _on_zones_event(self, _name: str, body: dict[str, Any]):
        if not body:
            return
        my_zone_updated: dict[str, Any] | None = None
        with self._lock:
            for key in ("zones", "zones_added", "zones_changed", "zones_seek_changed"):
                for z in body.get(key) or []:
                    zid = z.get("zone_id")
                    if not zid:
                        continue
                    self.zones.setdefault(zid, {}).update(z)

            for zid in body.get("zones_removed") or []:
                self.zones.pop(zid, None)

            mz = self._find_myflac_zone_unlocked()
            if mz:
                my_zone_updated = dict(mz)

        if key_has_structure := any(k in body for k in ("zones", "zones_added", "zones_removed", "zones_changed")):
            if key_has_structure:
                self._notify_status()

        if my_zone_updated and self._active_roon_track is not None:
            self._sync_active_track_metadata(my_zone_updated)

    def _find_myflac_zone_unlocked(self) -> dict[str, Any] | None:
        if self.preferred_zone_id and self.preferred_zone_id in self.zones:
            return self.zones[self.preferred_zone_id]
        target = (self.player_name or "MyFlac").strip().lower()
        for z in self.zones.values():
            if (z.get("display_name") or "").strip().lower() == target:
                return z
            for out in z.get("outputs") or []:
                if (out.get("display_name") or "").strip().lower() == target:
                    return z
        for z in self.zones.values():
            if "myflac" in (z.get("display_name") or "").lower():
                return z
        return None

    def get_myflac_zone(self) -> dict[str, Any] | None:
        with self._lock:
            z = self._find_myflac_zone_unlocked()
            return dict(z) if z else None

    def get_target_zone_id(self) -> str:
        z = self.get_myflac_zone()
        return z["zone_id"] if z else ""

    @staticmethod
    def _clean_text(text: str | None) -> str:
        if not text:
            return ""
        return re.sub(r"\[\[\d+\|([^\]]+)\]\]", r"\1", str(text)).strip()

    def get_image_url(self, image_key: str | None, size: int = 600) -> str:
        if not image_key or not self.host:
            return ""
        return (
            f"http://{self.host}:{self.port}/api/image/{urllib.parse.quote(str(image_key))}"
            f"?scale=fit&width={size}&height={size}&format=image/jpeg"
        )

    # -------------------------------------------------------------------------
    # Eventos desde RoonSlimBridge hacia el motor AudioEngine de MyFlac
    # -------------------------------------------------------------------------
    def _on_slim_name_changed(self, new_name: str):
        self.player_name = new_name
        self._save_config()
        self._notify_status()

    def _on_slim_stream_ready(self, sess: SlimStreamSession, gapless: bool):
        zone = self.get_myflac_zone() or {}
        np = zone.get("now_playing") or {}
        three = np.get("three_line") or {}
        two = np.get("two_line") or {}

        title = self._clean_text(three.get("line1") or two.get("line1") or np.get("one_line", {}).get("line1")) or "Roon Stream"
        artist = self._clean_text(three.get("line2") or two.get("line2")) or self.core_name or "Roon"
        album = self._clean_text(three.get("line3")) or "Roon Bridge"
        duration = float(np.get("length") or 0.0)
        seek_pos = float(np.get("seek_position") or 0.0)
        img_key = np.get("image_key") or ""
        cover_url = self.get_image_url(img_key, size=1000) if img_key else ""

        # Si el cambio viene de un seek en Roon sobre la misma canción, preservar offset de tiempo
        offset = self._pending_seek_offset if self._pending_seek_offset > 0 else (seek_pos if not gapless else 0.0)
        self._pending_seek_offset = 0.0

        track = AudioTrack(
            filepath=sess.url,
            filename=f"roon_{sess.seq}.{sess.ext}",
            title=title,
            artist=artist,
            album=album,
            album_artist=artist,
            track_number=0,
            duration=duration,
            sample_rate=sess.sample_rate,
            bits_per_sample=sess.bits_per_sample,
            channels=sess.channels,
            format_name="FLAC" if sess.ext == "flac" else "PCM",
            cover_url=cover_url,
            is_stream=True,
        )
        track.stream_id = f"roon:{img_key or sess.seq}"
        track._position_offset = offset  # type: ignore[attr-defined]
        track._custom_seek_cb = self.seek_bridge  # type: ignore[attr-defined]
        track._roon_seq = sess.seq  # type: ignore[attr-defined]
        self._active_roon_track = track

        if self.on_bridge_track:
            GLib.idle_add(lambda t=track, g=gapless: (self.on_bridge_track(t, g), False)[1])

    def _sync_active_track_metadata(self, zone: dict[str, Any]):
        track = self._active_roon_track
        if track is None:
            return
        np = zone.get("now_playing")
        if not np:
            return
        three = np.get("three_line") or {}
        two = np.get("two_line") or {}
        new_title = self._clean_text(three.get("line1") or two.get("line1"))
        new_artist = self._clean_text(three.get("line2") or two.get("line2"))
        new_album = self._clean_text(three.get("line3"))
        new_dur = float(np.get("length") or 0.0)
        img_key = np.get("image_key") or ""
        new_cover = self.get_image_url(img_key, size=1000) if img_key else ""

        changed = False
        if new_title and new_title != track.title:
            track.title = new_title
            changed = True
        if new_artist and new_artist != track.artist:
            track.artist = new_artist
            track.album_artist = new_artist
            changed = True
        if new_album and new_album != track.album:
            track.album = new_album
            changed = True
        if new_dur > 0 and abs(new_dur - track.duration) > 0.5:
            track.duration = new_dur
            changed = True
        if new_cover and new_cover != track.cover_url:
            track.cover_url = new_cover
            track.cover_data = None
            track._cover_state = "unloaded"
            changed = True

        if changed and self.on_bridge_metadata:
            info = {"track": track}
            GLib.idle_add(lambda d=info: (self.on_bridge_metadata(d), False)[1])

    def _on_slim_pause(self):
        if self.on_bridge_pause:
            GLib.idle_add(lambda: (self.on_bridge_pause(), False)[1])

    def _on_slim_resume(self):
        if self.on_bridge_resume:
            GLib.idle_add(lambda: (self.on_bridge_resume(), False)[1])

    def _on_slim_stop(self):
        self._active_roon_track = None
        if self.on_bridge_stop:
            GLib.idle_add(lambda: (self.on_bridge_stop(), False)[1])

    # -------------------------------------------------------------------------
    # Control de transporte bidireccional (MyFlac <-> Roon Core)
    # -------------------------------------------------------------------------
    def control_bridge(self, control: str) -> bool:
        """Envía play, pause, playpause, stop, next o previous a la zona MyFlac en Roon."""
        ws = self._ws
        zid = self.get_target_zone_id()
        if not ws or not ws.connected or not zid:
            return False
        try:
            ws.send_moo_request(f"{SVC_TRANSPORT}/control", {"zone_or_output_id": zid, "control": control})
            return True
        except Exception as e:
            log.warning("No se pudo enviar control '%s' a Roon: %s", control, e)
            return False

    def seek_bridge(self, seconds: float):
        """Solicita seek absoluto a Roon Core sobre la zona MyFlac."""
        ws = self._ws
        zid = self.get_target_zone_id()
        if not ws or not ws.connected or not zid:
            return
        self._pending_seek_offset = max(0.0, float(seconds))
        if self._active_roon_track is not None:
            self._active_roon_track._position_offset = self._pending_seek_offset  # type: ignore[attr-defined]
        try:
            ws.send_moo_request(
                f"{SVC_TRANSPORT}/seek",
                {"zone_or_output_id": zid, "how": "absolute", "seconds": round(seconds, 2)},
            )
        except Exception as e:
            log.warning("Error enviando seek a Roon: %s", e)

    # -------------------------------------------------------------------------
    # Exploración de catálogo y reproducción desde la pestaña Roon (Browse API)
    # -------------------------------------------------------------------------
    def _browse(self, opts: dict[str, Any]) -> dict[str, Any]:
        ws = self._ws
        if not ws or not ws.connected:
            raise QobuzError("No hay conexión activa con el servidor Roon")
        name, body = ws.request(f"{SVC_BROWSE}/browse", opts)
        if name != "Success":
            raise QobuzError(f"Error consultando Roon ({name})")
        return body

    def _load(self, hierarchy: str, session_key: str, offset: int = 0, count: int = 100) -> list[dict[str, Any]]:
        ws = self._ws
        if not ws or not ws.connected:
            return []
        opts: dict[str, Any] = {
            "hierarchy": hierarchy,
            "multi_session_key": session_key,
            "offset": offset,
            "count": count,
        }
        name, body = ws.request(f"{SVC_BROWSE}/load", opts)
        if name != "Success":
            return []
        return body.get("items") or []

    def _reset_and_load(self, hierarchy: str, session_key: str, limit: int = 60) -> list[dict[str, Any]]:
        zid = self.get_target_zone_id()
        opts: dict[str, Any] = {
            "hierarchy": hierarchy,
            "multi_session_key": session_key,
            "pop_all": True,
        }
        if zid:
            opts["zone_or_output_id"] = zid
        res = self._browse(opts)
        total = int((res.get("list") or {}).get("count") or 0)
        if total <= 0:
            return []
        return self._load(hierarchy, session_key, offset=0, count=min(limit, total))

    @staticmethod
    def _encode_nav_id(hierarchy: str, path_titles: list[str]) -> str:
        return json.dumps({"h": hierarchy, "p": path_titles}, ensure_ascii=False)

    @staticmethod
    def _decode_nav_id(raw_id: Any) -> tuple[str, list[str]]:
        s = str(raw_id)
        if s.startswith("playlist:"):
            s = s[len("playlist:") :]
        try:
            obj = json.loads(s)
            return str(obj.get("h") or "albums"), [str(x) for x in (obj.get("p") or [])]
        except Exception:
            return "albums", [s]

    @staticmethod
    def _step_token(idx: int, raw_title: str) -> str:
        return f"@{idx}:{raw_title}"

    @staticmethod
    def _split_step_token(step: str) -> tuple[int | None, str]:
        if step.startswith("@") and ":" in step:
            idx_str, rest = step[1:].split(":", 1)
            if idx_str.isdigit():
                return int(idx_str), rest
        return None, step

    def _find_step_unlocked(
        self,
        hierarchy: str,
        session_key: str,
        total: int,
        step: str,
    ) -> dict[str, Any] | None:
        idx_hint, target_title = self._split_step_token(step)
        if idx_hint is not None and 0 <= idx_hint < total:
            exact = self._load(hierarchy, session_key, offset=idx_hint, count=1)
            if exact and exact[0].get("title") == target_title and exact[0].get("item_key"):
                return exact[0]

        found_item: dict[str, Any] | None = None
        offset = 0
        low = target_title.lower()
        while offset < total and found_item is None:
            batch = self._load(hierarchy, session_key, offset=offset, count=100)
            if not batch:
                break
            for it in batch:
                if it.get("title") == target_title and it.get("hint") != "header" and it.get("item_key"):
                    found_item = it
                    break
            if found_item is None:
                for it in batch:
                    if (it.get("title") or "").lower() == low and it.get("hint") != "header" and it.get("item_key"):
                        found_item = it
                        break
            offset += len(batch)
        return found_item

    def _navigate_to_path_unlocked(
        self,
        hierarchy: str,
        session_key: str,
        path_titles: list[str],
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Navega desde la raíz de `hierarchy` siguiendo cada paso de `path_titles`."""
        zid = self.get_target_zone_id()
        base_opts: dict[str, Any] = {
            "hierarchy": hierarchy,
            "multi_session_key": session_key,
            "pop_all": True,
        }
        if zid:
            base_opts["zone_or_output_id"] = zid
        header = self._browse(base_opts)
        total = int((header.get("list") or {}).get("count") or 0)

        for step in path_titles:
            found_item = self._find_step_unlocked(hierarchy, session_key, total, step)
            if not found_item or not found_item.get("item_key"):
                _, clean_step = self._split_step_token(step)
                raise QobuzError(f"No se encontró «{clean_step}» en Roon")

            step_opts: dict[str, Any] = {
                "hierarchy": hierarchy,
                "multi_session_key": session_key,
                "item_key": found_item["item_key"],
            }
            if zid:
                step_opts["zone_or_output_id"] = zid
            header = self._browse(step_opts)
            total = int((header.get("list") or {}).get("count") or 0)

        items = self._load(hierarchy, session_key, offset=0, count=min(max(total, 50), 200)) if total > 0 else []
        return header, items

    def get_genres(self) -> list[QobuzGenre]:
        genres = [QobuzGenre(id=0, name=i18n.t("roon.all_genres"), slug="all")]
        if not self.is_logged_in:
            return genres
        try:
            with self._browse_lock:
                items = self._reset_and_load("genres", "roon_genres", limit=30)
            for idx, it in enumerate(items, start=1):
                title = self._clean_text(it.get("title"))
                if title and it.get("hint") != "header":
                    genres.append(QobuzGenre(id=idx, name=title, slug=it.get("title") or title))
        except Exception as e:
            log.debug("No se pudieron cargar géneros de Roon: %s", e)
        return genres

    def _genre_name(self, genre_id: int) -> str:
        if genre_id <= 0:
            return ""
        for g in self.get_genres():
            if g.id == genre_id:
                return g.slug
        return ""

    def get_connected_services(self) -> set[str]:
        """Devuelve qué servicios en la nube ('qobuz', 'tidal') están realmente vinculados en el Roon Core."""
        if not self.is_logged_in:
            return set()
        zid = self.get_target_zone_id()
        sk = "roon_root_services"
        try:
            with self._browse_lock:
                hdr = self._browse({
                    "hierarchy": "browse",
                    "multi_session_key": sk,
                    "pop_all": True,
                    **({"zone_or_output_id": zid} if zid else {}),
                })
                root = self._load("browse", sk, 0, min(int((hdr.get("list") or {}).get("count") or 0), 25))
            found: set[str] = set()
            for it in root:
                t = (it.get("title") or "").strip().lower()
                if t in ("qobuz", "tidal") and it.get("item_key"):
                    found.add(t)
            return found
        except Exception:
            return set()

    def _get_connected_service_albums(self, service_name: str, limit: int = 48) -> list[QobuzAlbum]:
        """Explora novedades de Qobuz o TIDAL integrados dentro de Roon Server."""
        zid = self.get_target_zone_id()
        sk = f"roon_svc_{service_name.lower()}"
        with self._browse_lock:
            hdr = self._browse({
                "hierarchy": "browse",
                "multi_session_key": sk,
                "pop_all": True,
                **({"zone_or_output_id": zid} if zid else {}),
            })
            root = self._load("browse", sk, 0, min(int((hdr.get("list") or {}).get("count") or 0), 20))
            svc_it = next(
                (it for it in root if (it.get("title") or "").strip().lower() == service_name.lower() and it.get("item_key")),
                None,
            )
            if not svc_it:
                return []

            path: list[str] = [svc_it["title"]]
            cur_hdr = self._browse({
                "hierarchy": "browse",
                "multi_session_key": sk,
                "item_key": svc_it["item_key"],
                **({"zone_or_output_id": zid} if zid else {}),
            })
            cur_items = self._load("browse", sk, 0, min(int((cur_hdr.get("list") or {}).get("count") or 0), 20))

            # Bajar hasta encontrar una lista de álbumes reales (p. ej. Qobuz -> New Releases -> Grand Selection, o TIDAL -> What's New -> Albums)
            for _ in range(3):
                if not cur_items:
                    break
                # Si los elementos ya tienen subtítulo de artista o imagen, ya estamos en la cuadrícula de álbumes
                if sum(1 for x in cur_items[:6] if x.get("subtitle") or x.get("image_key")) >= 2:
                    break
                preferred = next(
                    (
                        (i, x) for i, x in enumerate(cur_items)
                        if x.get("item_key") and any(
                            kw in (x.get("title") or "").lower()
                            for kw in ("new", "novedad", "what's new", "album", "álbum", "selection", "top")
                        )
                    ),
                    next(((i, x) for i, x in enumerate(cur_items) if x.get("item_key")), None),
                )
                if not preferred:
                    break
                p_idx, p_it = preferred
                path.append(self._step_token(p_idx, p_it["title"]))
                cur_hdr = self._browse({
                    "hierarchy": "browse",
                    "multi_session_key": sk,
                    "item_key": p_it["item_key"],
                    **({"zone_or_output_id": zid} if zid else {}),
                })
                cnt = int((cur_hdr.get("list") or {}).get("count") or 0)
                cur_items = self._load("browse", sk, 0, min(max(cnt, limit), limit))

            return self._items_to_albums(cur_items[:limit], "browse", path, badge=f"{service_name} · Roon")

    def get_featured_albums(self, category: str = "albums", genre_id: int = 0, limit: int = 48) -> list[QobuzAlbum]:
        self.last_error = ""
        if not self.is_logged_in:
            return []
        try:
            if category == "playlists":
                return self.get_user_playlists()
            if category == "radio":
                return self._get_live_radio(limit=limit)
            if category == "qobuz":
                return self._get_connected_service_albums("Qobuz", limit=limit)
            if category == "tidal":
                return self._get_connected_service_albums("TIDAL", limit=limit)

            with self._browse_lock:
                if genre_id > 0:
                    gname = self._genre_name(genre_id)
                    if gname:
                        _hdr, g_items = self._navigate_to_path_unlocked("genres", "roon_cat_genre", [gname])
                        alb_sub = next(
                            (
                                (i, it) for i, it in enumerate(g_items)
                                if it.get("hint") == "list"
                                and any(w in (it.get("title") or "").lower() for w in ("album", "álbum", "àlbum"))
                            ),
                            None,
                        )
                        if alb_sub and alb_sub[1].get("item_key"):
                            res = self._browse({
                                "hierarchy": "genres",
                                "multi_session_key": "roon_cat_genre",
                                "item_key": alb_sub[1]["item_key"],
                            })
                            cnt = int((res.get("list") or {}).get("count") or 0)
                            g_items = self._load("genres", "roon_cat_genre", offset=0, count=min(limit, max(cnt, 40)))
                            base_path = ["genres", gname, self._step_token(alb_sub[0], alb_sub[1]["title"])]
                        else:
                            base_path = ["genres", gname]
                        return self._items_to_albums(g_items, base_path[0], base_path[1:])

                items = self._reset_and_load("albums", "roon_cat_albums", limit=limit)
                return self._items_to_albums(items, "albums", [])
        except Exception as e:
            log.warning("Error cargando catálogo de Roon (%s): %s", category, e)
            self.last_error = str(e)
            return []

    def _get_live_radio(self, limit: int = 40) -> list[QobuzAlbum]:
        with self._browse_lock:
            items = self._reset_and_load("internet_radio", "roon_radio", limit=limit)
        radios: list[QobuzAlbum] = []
        for idx, it in enumerate(items):
            if it.get("hint") == "header" or not it.get("title"):
                continue
            raw_title = it["title"]
            title = self._clean_text(raw_title)
            nav_id = self._encode_nav_id("internet_radio", [self._step_token(idx, raw_title)])
            alb = QobuzAlbum(
                id=f"playlist:{nav_id}",
                title=title,
                artist=self._clean_text(it.get("subtitle")) or "Roon Live Radio",
                cover_url=self.get_image_url(it.get("image_key")),
                release_date="",
                hires=False,
                maximum_bit_depth=16,
                maximum_sampling_rate=44.1,
                genre_id=0,
                kind="playlist",
                tracks_count=1,
            )
            alb._custom_badge = "Live Radio"  # type: ignore[attr-defined]
            radios.append(alb)
        return radios

    def _items_to_albums(
        self,
        items: list[dict[str, Any]],
        hierarchy: str,
        prefix_path: list[str],
        kind: str = "album",
        badge: str = "Roon Lossless",
    ) -> list[QobuzAlbum]:
        albums: list[QobuzAlbum] = []
        for idx, it in enumerate(items):
            hint = it.get("hint")
            raw_title = (it.get("title") or "").strip()
            if not raw_title or hint in ("header", "action"):
                continue
            # Omitir el botón superior "Play ..." de las listas de Roon
            if hint == "action_list" and len(albums) == 0 and any(
                w in raw_title.lower() for w in ("play ", "reproducir", "reprodueix", "shuffle", "aleatorio")
            ):
                continue
            clean_title = self._clean_text(raw_title) or raw_title
            nav_id = self._encode_nav_id(hierarchy, [*prefix_path, self._step_token(idx, raw_title)])
            alb_id = f"playlist:{nav_id}" if kind == "playlist" else nav_id
            artist = self._clean_text(it.get("subtitle")) or self.core_name or "Roon"
            alb = QobuzAlbum(
                id=alb_id,
                title=clean_title,
                artist=artist,
                cover_url=self.get_image_url(it.get("image_key")),
                release_date="",
                hires=True,
                maximum_bit_depth=24,
                maximum_sampling_rate=192.0,
                genre_id=0,
                kind=kind,
            )
            alb._custom_badge = badge  # type: ignore[attr-defined]
            albums.append(alb)
        return albums

    def get_favorite_albums(self) -> list[QobuzAlbum]:
        return self.get_featured_albums(category="albums", limit=60)

    def get_user_playlists(self) -> list[QobuzAlbum]:
        self.last_error = ""
        if not self.is_logged_in:
            return []
        try:
            with self._browse_lock:
                items = self._reset_and_load("playlists", "roon_playlists", limit=60)
            return self._items_to_albums(items, "playlists", [], kind="playlist")
        except Exception as e:
            log.warning("Error obteniendo playlists de Roon: %s", e)
            self.last_error = str(e)
            return []

    def get_favorite_artists(self) -> list[QobuzArtist]:
        if not self.is_logged_in:
            return []
        try:
            with self._browse_lock:
                items = self._reset_and_load("artists", "roon_artists", limit=60)
            artists: list[QobuzArtist] = []
            for idx, it in enumerate(items):
                raw_title = (it.get("title") or "").strip()
                if not raw_title or it.get("hint") in ("header", "action", "action_list"):
                    continue
                nav_id = self._encode_nav_id("artists", [self._step_token(idx, raw_title)])
                artists.append(
                    QobuzArtist(
                        id=nav_id,  # type: ignore[arg-type]
                        name=self._clean_text(raw_title) or raw_title,
                        image_url=self.get_image_url(it.get("image_key")),
                        albums_count=self._parse_albums_count(it.get("subtitle")),
                    )
                )
            return artists
        except Exception as e:
            log.warning("Error obteniendo artistas de Roon: %s", e)
            return []

    def get_favorite_tracks(self) -> list[QobuzTrack]:
        """Obtiene canciones de la biblioteca de Roon (Explore -> Library -> Tracks)."""
        if not self.is_logged_in:
            return []
        zid = self.get_target_zone_id()
        sk = "roon_lib_tracks"
        try:
            with self._browse_lock:
                hdr = self._browse({
                    "hierarchy": "browse",
                    "multi_session_key": sk,
                    "pop_all": True,
                    **({"zone_or_output_id": zid} if zid else {}),
                })
                root = self._load("browse", sk, 0, min(int((hdr.get("list") or {}).get("count") or 0), 20))
                lib_idx_it = next(
                    (
                        (i, it) for i, it in enumerate(root)
                        if it.get("item_key") and any(w in (it.get("title") or "").lower() for w in ("library", "biblioteca"))
                    ),
                    (0, root[0]) if root and root[0].get("item_key") else None,
                )
                if not lib_idx_it:
                    return []
                l_hdr = self._browse({
                    "hierarchy": "browse",
                    "multi_session_key": sk,
                    "item_key": lib_idx_it[1]["item_key"],
                    **({"zone_or_output_id": zid} if zid else {}),
                })
                l_items = self._load("browse", sk, 0, min(int((l_hdr.get("list") or {}).get("count") or 0), 20))
                trk_idx_it = next(
                    (
                        (i, it) for i, it in enumerate(l_items)
                        if it.get("item_key") and any(w in (it.get("title") or "").lower() for w in ("track", "pista", "cancion", "cançon"))
                    ),
                    None,
                )
                if not trk_idx_it:
                    return []
                t_hdr = self._browse({
                    "hierarchy": "browse",
                    "multi_session_key": sk,
                    "item_key": trk_idx_it[1]["item_key"],
                    **({"zone_or_output_id": zid} if zid else {}),
                })
                t_cnt = int((t_hdr.get("list") or {}).get("count") or 0)
                t_items = self._load("browse", sk, 0, min(t_cnt, 80)) if t_cnt > 0 else []
                prefix = [
                    self._step_token(lib_idx_it[0], lib_idx_it[1]["title"]),
                    self._step_token(trk_idx_it[0], trk_idx_it[1]["title"]),
                ]
                return self._items_to_tracks(t_items, "browse", prefix)
        except Exception as e:
            log.warning("Error obteniendo canciones de biblioteca Roon: %s", e)
            return []

    @staticmethod
    def _parse_albums_count(subtitle: str | None) -> int:
        if not subtitle:
            return 0
        m = re.match(r"^\s*(\d+)\s+(?:album|álbum|àlbum)", subtitle.strip(), re.IGNORECASE)
        return int(m.group(1)) if m else 0

    def _items_to_tracks(
        self,
        items: list[dict[str, Any]],
        hierarchy: str,
        prefix_path: list[str],
    ) -> list[QobuzTrack]:
        tracks: list[QobuzTrack] = []
        n = 0
        for idx, it in enumerate(items):
            hint = it.get("hint")
            raw_title = (it.get("title") or "").strip()
            if not raw_title or hint in ("header", "action"):
                continue
            if idx == 0 and hint == "action_list" and any(
                w in raw_title.lower() for w in ("play ", "reproducir", "reprodueix", "shuffle", "aleatorio")
            ):
                continue
            n += 1
            clean_title = self._clean_text(raw_title) or raw_title
            sub = self._clean_text(it.get("subtitle")) or self.core_name or "Roon"
            nav_id = self._encode_nav_id(hierarchy, [*prefix_path, self._step_token(idx, raw_title)])
            tracks.append(
                QobuzTrack(
                    id=nav_id,  # type: ignore[arg-type]
                    title=clean_title,
                    artist=sub,
                    album_title="",
                    duration=0.0,
                    track_number=n,
                    hires=True,
                    bit_depth=24,
                    sample_rate=44100,
                    cover_url=self.get_image_url(it.get("image_key")),
                    streamable=True,
                    album_id="",
                )
            )
        return tracks

    # -------------------------------------------------------------------------
    # Búsqueda global en Roon (Biblioteca local + Qobuz/TIDAL conectados)
    # -------------------------------------------------------------------------
    def _open_global_search_unlocked(self, query: str, session_key: str) -> list[dict[str, Any]]:
        """
        Abre `Explore -> Library -> Search` con `input=query`, que en Roon Server ejecuta la
        búsqueda unificada sobre la biblioteca local y todos los servicios conectados (Qobuz, TIDAL...).
        """
        zid = self.get_target_zone_id()
        z_kw = {"zone_or_output_id": zid} if zid else {}

        hdr = self._browse({"hierarchy": "browse", "multi_session_key": session_key, "pop_all": True, **z_kw})
        root_cnt = int((hdr.get("list") or {}).get("count") or 0)
        root_items = self._load("browse", session_key, offset=0, count=min(root_cnt, 25)) if root_cnt > 0 else []

        prompt_item = next((it for it in root_items if it.get("input_prompt") and it.get("item_key")), None)
        if prompt_item is None:
            lib_item = next(
                (
                    it for it in root_items
                    if it.get("item_key") and any(w in (it.get("title") or "").lower() for w in ("library", "biblioteca"))
                ),
                root_items[0] if root_items and root_items[0].get("item_key") else None,
            )
            if lib_item is None:
                return []
            l_hdr = self._browse({
                "hierarchy": "browse",
                "multi_session_key": session_key,
                "item_key": lib_item["item_key"],
                **z_kw,
            })
            l_cnt = int((l_hdr.get("list") or {}).get("count") or 0)
            l_items = self._load("browse", session_key, offset=0, count=min(l_cnt, 25)) if l_cnt > 0 else []
            prompt_item = next((it for it in l_items if it.get("input_prompt") and it.get("item_key")), None)

        if prompt_item is None:
            return []

        for attempt in range(2):
            s_hdr = self._browse({
                "hierarchy": "browse",
                "multi_session_key": session_key,
                "item_key": prompt_item["item_key"],
                "input": query.strip(),
                **z_kw,
            })
            s_cnt = int((s_hdr.get("list") or {}).get("count") or 0)
            sections = self._load("browse", session_key, offset=0, count=min(s_cnt, 30)) if s_cnt > 0 else []
            is_empty = (not sections) or (
                len(sections) == 1 and (sections[0].get("title") or "").strip().lower() in ("no results", "sin resultados", "sense resultats")
            )
            if not is_empty or attempt == 1:
                return sections
            time.sleep(0.25)
            # Re-obtener el prompt_item fresco tras reset para el reintento
            self._browse({"hierarchy": "browse", "multi_session_key": session_key, "pop_levels": 1, **z_kw})
            l_items = self._load("browse", session_key, offset=0, count=25)
            fresh_prompt = next((it for it in l_items if it.get("input_prompt") and it.get("item_key")), None)
            if fresh_prompt is None:
                return sections
            prompt_item = fresh_prompt
        return []

    def _run_search_section_unlocked(
        self,
        query: str,
        section_keywords: tuple[str, ...],
        session_key: str,
        limit: int = 45,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        sections = self._open_global_search_unlocked(query, session_key)
        if not sections:
            return [], []
        target_sec = next(
            (
                it for it in sections
                if it.get("item_key")
                and any(kw in (it.get("title") or "").lower() for kw in section_keywords)
            ),
            None,
        )
        if not target_sec:
            return [], []

        zid = self.get_target_zone_id()
        r_hdr = self._browse({
            "hierarchy": "browse",
            "multi_session_key": session_key,
            "item_key": target_sec["item_key"],
            **({"zone_or_output_id": zid} if zid else {}),
        })
        r_cnt = int((r_hdr.get("list") or {}).get("count") or 0)
        results = self._load("browse", session_key, offset=0, count=min(r_cnt, limit)) if r_cnt > 0 else []
        return results, ["__search__", query.strip(), target_sec["title"]]

    def search_all(
        self,
        query: str,
        is_cancelled: Callable[[], bool] | None = None,
    ) -> tuple[list[QobuzArtist], list[QobuzAlbum], list[QobuzTrack]]:
        """
        Busca simultáneamente Artistas, Álbumes y Canciones en Roon (librería local + Qobuz/TIDAL)
        reutilizando una única sesión de búsqueda para máxima velocidad.
        """
        q = query.strip()
        if not q or not self.is_logged_in:
            return [], [], []
        if is_cancelled and is_cancelled():
            return [], [], []
        self.last_error = ""
        zid = self.get_target_zone_id()
        z_kw = {"zone_or_output_id": zid} if zid else {}
        sk = "roon_search_all"

        artists: list[QobuzArtist] = []
        albums: list[QobuzAlbum] = []
        tracks: list[QobuzTrack] = []

        try:
            with self._browse_lock:
                if is_cancelled and is_cancelled():
                    return [], [], []
                sections = self._open_global_search_unlocked(q, sk)
                if not sections:
                    return [], [], []

                def enter_section(cur_sections: list[dict[str, Any]], kws: tuple[str, ...], max_items: int):
                    sec = next(
                        (
                            it for it in cur_sections
                            if it.get("item_key")
                            and any(kw in (it.get("title") or "").lower() for kw in kws)
                        ),
                        None,
                    )
                    if not sec:
                        return None, [], cur_sections
                    sec_title = sec["title"]
                    rh = self._browse({"hierarchy": "browse", "multi_session_key": sk, "item_key": sec["item_key"], **z_kw})
                    rc = int((rh.get("list") or {}).get("count") or 0)
                    res = self._load("browse", sk, offset=0, count=min(rc, max_items)) if rc > 0 else []
                    ph = self._browse({"hierarchy": "browse", "multi_session_key": sk, "pop_levels": 1, **z_kw})
                    pc = int((ph.get("list") or {}).get("count") or 0)
                    refreshed = self._load("browse", sk, offset=0, count=min(pc, 30)) if pc > 0 else []
                    return sec_title, res, refreshed

                # 1. Artistas
                art_sec_title, art_items, sections = enter_section(sections, ("artist", "artista", "artistes"), 15)
                if art_sec_title and art_items:
                    spath = ["__search__", q, art_sec_title]
                    for idx, it in enumerate(art_items):
                        raw_title = (it.get("title") or "").strip()
                        if not raw_title or it.get("hint") in ("header", "action"):
                            continue
                        nav_id = self._encode_nav_id("browse", [*spath, self._step_token(idx, raw_title)])
                        artists.append(
                            QobuzArtist(
                                id=nav_id,  # type: ignore[arg-type]
                                name=self._clean_text(raw_title) or raw_title,
                                image_url=self.get_image_url(it.get("image_key")),
                                albums_count=self._parse_albums_count(it.get("subtitle")),
                            )
                        )

                if is_cancelled and is_cancelled():
                    return artists, albums, tracks

                # 2. Álbumes (locales + Qobuz + TIDAL)
                alb_sec_title, alb_items, sections = enter_section(sections, ("album", "álbum", "àlbum"), 40)
                if alb_sec_title and alb_items:
                    albums = self._items_to_albums(alb_items, "browse", ["__search__", q, alb_sec_title])
                    self._search_albums_cache[q.lower()] = (time.monotonic(), list(albums))

                if is_cancelled and is_cancelled():
                    return artists, albums, tracks

                # 3. Canciones (locales + Qobuz + TIDAL)
                trk_sec_title, trk_items, _ = enter_section(sections, ("track", "pista", "cancion", "cançon"), 40)
                if trk_sec_title and trk_items:
                    tracks = self._items_to_tracks(trk_items, "browse", ["__search__", q, trk_sec_title])

            return artists, albums, tracks
        except Exception as e:
            log.warning("Error en búsqueda unificada de Roon ('%s'): %s", q, e)
            self.last_error = str(e)
            return artists, albums, tracks

    def search_catalog(self, query: str) -> list[QobuzAlbum]:
        if not query.strip() or not self.is_logged_in:
            return []
        self.last_error = ""
        try:
            with self._browse_lock:
                items, spath = self._run_search_section_unlocked(
                    query,
                    ("album", "álbum", "àlbum"),
                    "roon_search_alb",
                )
            return self._items_to_albums(items, "browse", spath) if items else []
        except Exception as e:
            log.warning("Error buscando álbumes en Roon ('%s'): %s", query, e)
            self.last_error = str(e)
            return []

    def search_artists(self, query: str) -> list[QobuzArtist]:
        if not query.strip() or not self.is_logged_in:
            return []
        try:
            with self._browse_lock:
                items, spath = self._run_search_section_unlocked(
                    query,
                    ("artist", "artista", "artistes"),
                    "roon_search_art",
                    limit=20,
                )
            artists: list[QobuzArtist] = []
            for idx, it in enumerate(items):
                raw_title = (it.get("title") or "").strip()
                if not raw_title or it.get("hint") in ("header", "action"):
                    continue
                nav_id = self._encode_nav_id("browse", [*spath, self._step_token(idx, raw_title)])
                artists.append(
                    QobuzArtist(
                        id=nav_id,  # type: ignore[arg-type]
                        name=self._clean_text(raw_title) or raw_title,
                        image_url=self.get_image_url(it.get("image_key")),
                        albums_count=self._parse_albums_count(it.get("subtitle")),
                    )
                )
            return artists
        except Exception as e:
            log.warning("Error buscando artistas en Roon ('%s'): %s", query, e)
            return []

    def search_tracks(self, query: str) -> list[QobuzTrack]:
        if not query.strip() or not self.is_logged_in:
            return []
        try:
            with self._browse_lock:
                items, spath = self._run_search_section_unlocked(
                    query,
                    ("track", "pista", "cancion", "cançon"),
                    "roon_search_trk",
                    limit=40,
                )
            return self._items_to_tracks(items, "browse", spath) if items else []
        except Exception as e:
            log.warning("Error buscando canciones en Roon ('%s'): %s", query, e)
            return []

    def _navigate_any_path_unlocked(
        self,
        hierarchy: str,
        session_key: str,
        path: list[str],
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        if len(path) >= 3 and path[0] == "__search__":
            query = path[1]
            sec_title = path[2]
            rest = path[3:]
            zid = self.get_target_zone_id()
            z_kw = {"zone_or_output_id": zid} if zid else {}

            sections = self._open_global_search_unlocked(query, session_key)
            if not sections:
                raise QobuzError("Búsqueda no disponible en este servidor Roon")
            sec = next((it for it in sections if it.get("title") == sec_title and it.get("item_key")), None)
            if sec is None:
                sec = next(
                    (it for it in sections if (it.get("title") or "").lower() == sec_title.lower() and it.get("item_key")),
                    None,
                )
            if not sec:
                raise QobuzError(f"Sección «{sec_title}» no encontrada")

            cur_hdr = self._browse({
                "hierarchy": "browse",
                "multi_session_key": session_key,
                "item_key": sec["item_key"],
                **z_kw,
            })
            total = int((cur_hdr.get("list") or {}).get("count") or 0)
            for step in rest:
                found = self._find_step_unlocked("browse", session_key, total, step)
                if not found or not found.get("item_key"):
                    _, clean_step = self._split_step_token(step)
                    raise QobuzError(f"Elemento «{clean_step}» no encontrado")
                cur_hdr = self._browse({
                    "hierarchy": "browse",
                    "multi_session_key": session_key,
                    "item_key": found["item_key"],
                    **z_kw,
                })
                total = int((cur_hdr.get("list") or {}).get("count") or 0)

            items = self._load("browse", session_key, 0, min(max(total, 50), 200)) if total > 0 else []
            return cur_hdr, items
        return self._navigate_to_path_unlocked(hierarchy, session_key, path)

    def get_album(self, album_id: str) -> QobuzAlbum | None:
        self.last_error = ""
        hierarchy, path = self._decode_nav_id(album_id)
        effective_path = list(path)
        zid = self.get_target_zone_id()
        z_kw = {"zone_or_output_id": zid} if zid else {}
        nav_hierarchy = "browse" if (effective_path and effective_path[0] == "__search__") else hierarchy

        try:
            with self._browse_lock:
                try:
                    hdr, items = self._navigate_any_path_unlocked(hierarchy, "roon_detail", effective_path)
                except QobuzError:
                    # La clasificación en la nube de Roon (Qobuz/TIDAL) puede variar entre dos búsquedas
                    # del mismo artista: si no aparece en la búsqueda original, buscar directamente por el título del álbum
                    if effective_path and effective_path[0] == "__search__" and len(effective_path) >= 4:
                        _, alb_raw_title = self._split_step_token(effective_path[-1])
                        alb_clean = self._clean_text(alb_raw_title) or alb_raw_title
                        fallback_path = ["__search__", alb_clean, "Albums", alb_raw_title]
                        hdr, items = self._navigate_any_path_unlocked("browse", "roon_detail", fallback_path)
                        effective_path = fallback_path
                        hierarchy = "browse"
                        nav_hierarchy = "browse"
                    else:
                        raise
                # En resultados de búsqueda de Roon (o álbumes con varias ediciones Local/Qobuz/TIDAL),
                # el primer nivel muestra las versiones del disco (todos `hint == "list"` sin acciones aún).
                for _ in range(2):
                    if (
                        items
                        and not any(it.get("hint") in ("action_list", "action") for it in items)
                        and items[0].get("hint") == "list"
                        and items[0].get("item_key")
                    ):
                        first_ver = items[0]
                        effective_path.append(self._step_token(0, first_ver.get("title") or ""))
                        hdr = self._browse({
                            "hierarchy": nav_hierarchy,
                            "multi_session_key": "roon_detail",
                            "item_key": first_ver["item_key"],
                            **z_kw,
                        })
                        cnt = int((hdr.get("list") or {}).get("count") or 0)
                        items = self._load(nav_hierarchy, "roon_detail", 0, min(max(cnt, 50), 200)) if cnt > 0 else []
                    else:
                        break
        except Exception as e:
            log.warning("Error obteniendo pistas de álbum en Roon (%s): %s", album_id, e)
            self.last_error = str(e)
            return None

        lst = hdr.get("list") or {}
        _, fallback_title = self._split_step_token(effective_path[-1]) if effective_path else (None, "Álbum")
        title = self._clean_text(lst.get("title")) or self._clean_text(fallback_title) or "Álbum"
        artist = self._clean_text(lst.get("subtitle")) or self.core_name or "Roon"
        cover_url = self.get_image_url(lst.get("image_key"), size=800)

        alb = QobuzAlbum(
            id=str(album_id),
            title=title,
            artist=artist,
            cover_url=cover_url,
            release_date="",
            hires=True,
            maximum_bit_depth=24,
            maximum_sampling_rate=192.0,
            genre_id=0,
            kind="playlist" if str(album_id).startswith("playlist:") else "album",
        )
        alb._custom_badge = "Roon Lossless"  # type: ignore[attr-defined]

        tracks: list[QobuzTrack] = []
        track_num = 0
        for idx, it in enumerate(items):
            hint = it.get("hint")
            raw_it_title = (it.get("title") or "").strip()
            if not raw_it_title or hint == "header":
                continue
            # El primer elemento en Roon suele ser el botón global "Play Album" / "Play Playlist"
            if idx == 0 and hint in ("action_list", "action") and any(
                w in raw_it_title.lower() for w in ("play ", "reproducir", "reprodueix", "shuffle", "aleatorio")
            ):
                continue
            track_num += 1
            cleaned_it = self._clean_text(raw_it_title) or raw_it_title
            clean_title = re.sub(r"^\d+[\.\-\s]+", "", cleaned_it).strip() or cleaned_it
            sub = self._clean_text(it.get("subtitle")) or artist
            t_nav_id = self._encode_nav_id(hierarchy, [*effective_path, self._step_token(idx, raw_it_title)])
            qt = QobuzTrack(
                id=t_nav_id,  # type: ignore[arg-type]
                title=clean_title,
                artist=sub,
                album_title=title,
                duration=0.0,
                track_number=track_num,
                hires=True,
                bit_depth=24,
                sample_rate=44100,
                cover_url=self.get_image_url(it.get("image_key")) or cover_url,
                streamable=True,
                album_id=str(album_id),
            )
            tracks.append(qt)

        # Para emisoras de Live Radio que se abren directamente como acción reproducible
        if not tracks and hierarchy == "internet_radio":
            tracks.append(
                QobuzTrack(
                    id=str(album_id).removeprefix("playlist:"),  # type: ignore[arg-type]
                    title=title,
                    artist=artist,
                    album_title="Roon Live Radio",
                    duration=0.0,
                    track_number=1,
                    hires=False,
                    bit_depth=16,
                    sample_rate=44100,
                    cover_url=cover_url,
                    streamable=True,
                    album_id=str(album_id),
                )
            )

        alb.tracks = tracks
        alb.tracks_count = len(tracks)
        return alb

    def get_playlist(self, playlist_id: str) -> QobuzAlbum | None:
        return self.get_album(playlist_id)

    def get_artist(self, artist_id: Any) -> QobuzArtist | None:
        hierarchy, path = self._decode_nav_id(artist_id)
        try:
            with self._browse_lock:
                hdr, _ = self._navigate_any_path_unlocked(hierarchy, "roon_artist_info", path)
            lst = hdr.get("list") or {}
            _, fallback_name = self._split_step_token(path[-1]) if path else (None, "Artista")
            return QobuzArtist(
                id=str(artist_id),  # type: ignore[arg-type]
                name=self._clean_text(lst.get("title")) or self._clean_text(fallback_name) or "Artista",
                image_url=self.get_image_url(lst.get("image_key"), size=800),
                albums_count=self._parse_albums_count(lst.get("subtitle")),
            )
        except Exception as e:
            log.warning("Error obteniendo artista en Roon: %s", e)
            return None

    def get_artist_releases(self, artist_id: Any, _release_type: str = "album") -> list[QobuzAlbum]:
        """
        Obtiene la discografía de un artista combinando los discos de la biblioteca local de Roon
        con los álbumes disponibles en los servicios conectados (Qobuz / TIDAL).
        """
        hierarchy, path = self._decode_nav_id(artist_id)
        try:
            local_albums: list[QobuzAlbum] = []
            artist_name = ""
            streaming_albums: list[QobuzAlbum] = []
            with self._browse_lock:
                hdr, items = self._navigate_any_path_unlocked(hierarchy, "roon_artist_disc", path)
                lst = hdr.get("list") or {}
                _, fallback_name = self._split_step_token(path[-1]) if path else (None, "")
                artist_name = self._clean_text(lst.get("title")) or self._clean_text(fallback_name)
                sub_raw = (lst.get("subtitle") or "").strip().lower()
                # Nota: cuando un artista tiene "0 Albums" en la librería local, Roon Browse devuelve
                # el listado general completo de la biblioteca local en lugar de vacío. Lo filtramos:
                has_local = not sub_raw.startswith("0 ")
                if has_local and items:
                    local_albums = self._items_to_albums(items, hierarchy, path)

                # Añadir discografía de Qobuz/TIDAL conectados en Roon (reutilizando caché reciente si existe)
                if artist_name:
                    norm_artist = artist_name.lower()
                    cached = self._search_albums_cache.get(norm_artist)
                    candidates: list[QobuzAlbum] = []
                    if cached and (time.monotonic() - cached[0]) < 60.0:
                        candidates = cached[1]
                    else:
                        s_items, s_path = self._run_search_section_unlocked(
                            artist_name,
                            ("album", "álbum", "àlbum"),
                            "roon_artist_stream_disc",
                            limit=50,
                        )
                        if s_items:
                            candidates = self._items_to_albums(s_items, "browse", s_path)
                            self._search_albums_cache[norm_artist] = (time.monotonic(), candidates)
                    for cand in candidates:
                        if norm_artist in cand.artist.lower() or not local_albums:
                            streaming_albums.append(cand)

            seen_titles = {a.title.strip().lower() for a in local_albums}
            merged = list(local_albums)
            for sa in streaming_albums:
                key = sa.title.strip().lower()
                if key not in seen_titles:
                    seen_titles.add(key)
                    merged.append(sa)
            if artist_name and merged:
                self._apply_original_years(merged, artist_hint=artist_name)
            return merged
        except Exception as e:
            log.warning("Error cargando discografía de artista en Roon: %s", e)
            return []

    @staticmethod
    def _normalize_album_key(title: str, strip_editions: bool = True) -> str:
        import unicodedata

        s = re.sub(r"[\u2010-\u2015\u2212]", "-", title or "")
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()
        if strip_editions:
            # Quitar sufijos de reediciones/remasters/BSO entre paréntesis o corchetes para encontrar el año original
            s = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", s)
            s = re.sub(r"\s*-\s*(?:remaster(?:ed)?|deluxe|limited|anniversary|special|bonus|expanded).*$", " ", s)
        # Unificar conectores y "Vol. N" ("Téo & Téa" == "Téo and Téa", "Vol. 1" == "1")
        s = s.replace("&", " and ")
        s = re.sub(r"\b(?:vol(?:ume)?\.?)\s*(\d+)\b", r"\1", s)
        s = re.sub(r"[^a-z0-9]+", " ", s).strip()
        return s

    @staticmethod
    def _title_tokens(norm_key: str) -> set[str]:
        stop = {
            "the", "and", "of", "from", "for", "in", "at", "on", "to", "a", "an", "de", "la", "le", "les", "du",
            "vol", "volume", "limited", "edition", "remaster", "remastered", "deluxe", "bonus", "special",
            "original", "soundtrack", "motion", "picture", "live",
        }
        return {w for w in norm_key.split() if len(w) >= 2 and w not in stop}

    @staticmethod
    def _num_tokens(norm_key: str) -> set[str]:
        return {w for w in norm_key.split() if w.isdigit()}

    def _fetch_original_years_for_artist(self, artist_name: str) -> dict[str, str]:
        """
        Obtiene un mapa `{titulo_normalizado: 'YYYY'}` con el año de lanzamiento ORIGINAL más antiguo
        de cada disco del artista (nunca el de reediciones/remasters), combinando:
        1. La base de datos local de MyFlac (columna `date`, instantáneo y offline)
        2. En paralelo: MusicBrainz (`primarytype:Album`), Wikidata SPARQL y iTunes Search API
        """
        cache_key = self._normalize_album_key(artist_name, strip_editions=False)
        if not cache_key:
            return {}
        if cache_key in self._artist_years_cache:
            return self._artist_years_cache[cache_key]

        # Normalizar guiones Unicode que envía Roon (p. ej. 'Jean‐Michel Jarre' U+2010 -> ASCII '-')
        import unicodedata
        from concurrent.futures import ThreadPoolExecutor

        artist_clean = re.sub(r"[\u2010-\u2015\u2212]", "-", artist_name or "").strip()
        artist_ascii = unicodedata.normalize("NFKD", artist_clean).encode("ascii", "ignore").decode("ascii").strip() or artist_clean

        years: dict[str, str] = {}
        ua = f"MyFlac/{__version__} ( https://github.com/maestebanc/MyFlac )"

        def record(raw_title: str, date_str: str):
            m = re.match(r"^\s*(\d{4})", str(date_str or ""))
            if not m:
                return
            yr = m.group(1)
            if not (1900 <= int(yr) <= 2100):
                return
            for k in (
                self._normalize_album_key(raw_title, strip_editions=False),
                self._normalize_album_key(raw_title, strip_editions=True),
            ):
                if not k:
                    continue
                prev = years.get(k)
                if prev is None or yr < prev:
                    years[k] = yr

        # 1. Biblioteca local SQLite de MyFlac (sin red, <2ms)
        try:
            import sqlite3

            db_path = Path.home() / ".local" / "share" / "myflac" / "library.db"
            if db_path.is_file():
                con = sqlite3.connect(str(db_path), timeout=1.0)
                try:
                    variants = {
                        artist_clean.lower(),
                        artist_ascii.lower(),
                        artist_ascii.lower().replace("-", " "),
                    }
                    for v in variants:
                        if not v:
                            continue
                        like = f"%{v}%"
                        rows = con.execute(
                            "SELECT album, MIN(date) FROM tracks WHERE date IS NOT NULL AND date != '' "
                            "AND (LOWER(artist) LIKE ? OR LOWER(album_artist) LIKE ?) GROUP BY album",
                            (like, like),
                        ).fetchall()
                        for alb_title, dt in rows:
                            if alb_title and dt:
                                record(str(alb_title), str(dt))
                finally:
                    con.close()
        except Exception:
            pass

        # 2. Fuentes remotas en paralelo: MusicBrainz + Wikidata SPARQL + iTunes
        def fetch_musicbrainz() -> list[tuple[str, str]]:
            out: list[tuple[str, str]] = []
            try:
                mb_q = urllib.parse.quote(f'artist:"{artist_ascii}" AND primarytype:Album')
                u_rg = f"https://musicbrainz.org/ws/2/release-group/?query={mb_q}&limit=100&fmt=json"
                req = urllib.request.Request(u_rg, headers={"User-Agent": ua, "Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=4.0) as r2:
                    rg_data = json.loads(r2.read().decode("utf-8", errors="replace"))
                for rg in rg_data.get("release-groups") or []:
                    t = rg.get("title") or ""
                    d = rg.get("first-release-date") or ""
                    if t and d:
                        out.append((t, d))
            except Exception as e:
                log.debug("MusicBrainz release-groups no disponible para '%s': %s", artist_ascii, e)
            return out

        def fetch_wikidata() -> list[tuple[str, str]]:
            out: list[tuple[str, str]] = []
            try:
                art_esc = artist_ascii.replace("\\", "\\\\").replace('"', '\\"')
                sparql = (
                    "SELECT ?title (MIN(YEAR(?date)) AS ?yr) WHERE { "
                    f'?artist rdfs:label "{art_esc}"@en . '
                    "?album wdt:P175 ?artist ; wdt:P577 ?date ; rdfs:label ?title . "
                    'FILTER(LANG(?title) = "en") '
                    "} GROUP BY ?title"
                )
                u_wd = "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(sparql)
                req = urllib.request.Request(
                    u_wd, headers={"User-Agent": ua, "Accept": "application/sparql-results+json"}
                )
                with urllib.request.urlopen(req, timeout=4.0) as r_wd:
                    bindings = json.loads(r_wd.read().decode("utf-8", errors="replace")).get("results", {}).get("bindings") or []
                for row in bindings:
                    t = (row.get("title") or {}).get("value") or ""
                    yr = (row.get("yr") or {}).get("value") or ""
                    if t and yr:
                        out.append((t, yr))
            except Exception as e:
                log.debug("Wikidata no disponible para '%s': %s", artist_ascii, e)
            return out

        def fetch_itunes() -> list[tuple[str, str]]:
            out: list[tuple[str, str]] = []
            try:
                url = (
                    "https://itunes.apple.com/search?"
                    f"term={urllib.parse.quote(artist_ascii)}&entity=album&limit=150&country=es"
                )
                req = urllib.request.Request(url, headers={"User-Agent": ua})
                with urllib.request.urlopen(req, timeout=4.0) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                target_words = [w for w in cache_key.split() if len(w) >= 3]
                for item in data.get("results") or []:
                    art = self._normalize_album_key(item.get("artistName") or "", strip_editions=False)
                    if target_words and not any(w in art for w in target_words):
                        continue
                    col = item.get("collectionName") or ""
                    rdate = item.get("releaseDate") or ""
                    if col and rdate:
                        out.append((col, rdate))
            except Exception as e:
                log.debug("No se pudieron consultar años en iTunes para '%s': %s", artist_name, e)
            return out

        with ThreadPoolExecutor(max_workers=3) as pool:
            f_mb = pool.submit(fetch_musicbrainz)
            f_wd = pool.submit(fetch_wikidata)
            f_it = pool.submit(fetch_itunes)
            for fut in (f_mb, f_wd, f_it):
                try:
                    for raw_t, raw_d in fut.result():
                        record(raw_t, raw_d)
                except Exception:
                    pass

        self._artist_years_cache[cache_key] = years
        return years

    def _lookup_single_album_year(self, album_title: str, artist_ascii: str) -> str:
        """Resuelve el año original de un álbum concreto que no apareció en la consulta general del artista."""
        ua = f"MyFlac/{__version__} ( https://github.com/maestebanc/MyFlac )"
        clean_alb = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", album_title or "")
        clean_alb = re.sub(
            r"\s*[-–—]\s*(?:remaster(?:ed)?|deluxe|limited|anniversary|special|bonus|expanded).*$",
            " ",
            clean_alb,
            flags=re.IGNORECASE,
        )
        clean_alb = re.sub(r'["“”]', "", clean_alb).strip()
        if not clean_alb:
            return ""
        alb_norm = self._normalize_album_key(clean_alb, strip_editions=True)
        alb_toks = self._title_tokens(alb_norm)
        alb_nums = self._num_tokens(alb_norm)
        art_last = artist_ascii.split()[-1].lower() if artist_ascii else ""

        # 1. Búsqueda directa en iTunes (global) por título + artista
        try:
            u = f"https://itunes.apple.com/search?term={urllib.parse.quote(f'{clean_alb} {artist_ascii}')}&entity=album&limit=5"
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ua}), timeout=3.0) as r:
                res = json.loads(r.read().decode("utf-8", errors="replace")).get("results") or []
            yrs: list[str] = []
            for x in res:
                rd = (x.get("releaseDate") or "")[:4]
                if not re.match(r"^(19\d{2}|20[0-2]\d)$", rd):
                    continue
                if art_last and art_last not in (x.get("artistName") or "").lower():
                    continue
                x_norm = self._normalize_album_key(x.get("collectionName") or "", strip_editions=True)
                x_toks = self._title_tokens(x_norm)
                x_nums = self._num_tokens(x_norm)
                if alb_nums and x_nums and alb_nums != x_nums:
                    continue
                if alb_toks and x_toks and (alb_toks.issubset(x_toks) or x_toks.issubset(alb_toks)):
                    yrs.append(rd)
            if yrs:
                return min(yrs)
        except Exception:
            pass

        # 2. Wikipedia directo por título exacto del álbum (p. ej. "Interior_Music") verificando el artista
        for candidate in (clean_alb, f"{clean_alb} (album)"):
            try:
                su = f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(candidate.replace(' ', '_'))}"
                with urllib.request.urlopen(urllib.request.Request(su, headers={"User-Agent": ua}), timeout=2.5) as sr:
                    extract = json.loads(sr.read().decode("utf-8", errors="replace")).get("extract") or ""
                if art_last and art_last not in extract.lower():
                    continue
                m = re.search(r"\b(19[5-9]\d|20[0-2]\d)\b", extract)
                if m:
                    return m.group(1)
            except Exception:
                pass
        return ""

    def _apply_original_years(self, albums: list[QobuzAlbum], artist_hint: str = ""):
        if not albums:
            return
        artist = artist_hint or (albums[0].artist if albums else "")
        if not artist:
            return
        years = self._fetch_original_years_for_artist(artist)
        year_tokens = [(mk, mv, self._title_tokens(mk), self._num_tokens(mk)) for mk, mv in years.items()]
        unresolved: list[QobuzAlbum] = []

        for alb in albums:
            if alb.release_date:
                continue
            k_full = self._normalize_album_key(alb.title, strip_editions=False)
            k_base = self._normalize_album_key(alb.title, strip_editions=True)
            a_nums = self._num_tokens(k_base or k_full)
            yr = years.get(k_full) or years.get(k_base)
            if not yr and k_base and len(k_base) >= 4:
                best: str | None = None
                for mk, mv, _toks, m_nums in year_tokens:
                    if a_nums and m_nums and a_nums != m_nums:
                        continue
                    if len(mk) >= 4 and (k_base in mk or mk in k_base):
                        if best is None or mv < best:
                            best = mv
                yr = best
            if not yr:
                a_toks = self._title_tokens(k_base or k_full)
                if len(a_toks) >= 2:
                    best = None
                    for _mk, mv, m_toks, m_nums in year_tokens:
                        if a_nums and m_nums and a_nums != m_nums:
                            continue
                        if len(m_toks) >= 2 and (a_toks.issubset(m_toks) or m_toks.issubset(a_toks)):
                            if best is None or mv < best:
                                best = mv
                    yr = best
            if not yr:
                m = re.search(r"\b(19\d{2}|20[0-2]\d)\b", alb.title or "")
                if m:
                    yr = m.group(1)
            if yr:
                alb.release_date = yr
            else:
                unresolved.append(alb)

        # Para los pocos álbumes raros sin año (p. ej. ediciones limitadas/promo), consulta en paralelo (máx 6)
        if unresolved:
            import unicodedata
            from concurrent.futures import ThreadPoolExecutor

            art_clean = re.sub(r"[\u2010-\u2015\u2212]", "-", artist).strip()
            art_ascii = unicodedata.normalize("NFKD", art_clean).encode("ascii", "ignore").decode("ascii").strip() or art_clean
            targets = unresolved[:6]
            with ThreadPoolExecutor(max_workers=4) as pool:
                found_years = list(pool.map(lambda a: self._lookup_single_album_year(a.title, art_ascii), targets))
            for alb, fy in zip(targets, found_years):
                if fy:
                    alb.release_date = fy
                    k = self._normalize_album_key(alb.title, strip_editions=True)
                    if k:
                        years[k] = fy

    def play_roon_nav(self, nav_id: str, mode: str = "play_now"):
        """
        Ordena a Roon Core reproducir (o poner en cola) el elemento indicado por `nav_id`
        hacia la zona Roon Bridge «MyFlac».
        `mode`: "play_now" | "play_from_here" | "play_next" | "queue"
        """
        zid = self._require_zone_id()
        if mode in ("play_now", "play_from_here"):
            self._play_generation += 1
        with self._browse_lock:
            nav_hierarchy, actions = self._resolve_actions_unlocked(nav_id, zid)
            if actions is None:
                return
            chosen = self._pick_action(actions, mode) or actions[0]
            self._run_action_unlocked(nav_hierarchy, zid, chosen)

    def play_roon_from_here(self, track_nav_ids: list[str]):
        """
        Reproduce la primera pista de `track_nav_ids` y deja detrás, en orden, todas las demás
        (normalmente el resto del disco o de la lista desde la canción elegida).

        La API de Roon solo ofrece «Play Now», «Add Next», «Queue» y «Start Radio» en las pistas,
        sin «Play From Here». Por eso: «Play Now» en la elegida y, después, «Add Next» con las
        siguientes en orden inverso, ya que cada «Add Next» se coloca justo tras la que suena.
        Si el servidor sí ofrece «Play From Here», se usa directamente.
        """
        ids = [str(t) for t in track_nav_ids if t]
        if not ids:
            return
        zid = self._require_zone_id()
        self._play_generation += 1
        generation = self._play_generation

        with self._browse_lock:
            nav_hierarchy, actions = self._resolve_actions_unlocked(ids[0], zid)
            if actions is None:
                return
            from_here = self._pick_action(actions, "play_from_here", strict=True)
            if from_here is not None:
                self._run_action_unlocked(nav_hierarchy, zid, from_here)
                return
            self._run_action_unlocked(nav_hierarchy, zid, self._pick_action(actions, "play_now") or actions[0])

        # El resto, fuera del bloqueo para no frenar otras consultas mientras se añaden
        for nav_id in reversed(ids[1:]):
            if generation != self._play_generation:
                log.info("Roon: se deja de añadir pistas, hay una orden de reproducción más reciente")
                return
            try:
                with self._browse_lock:
                    nav_hierarchy, actions = self._resolve_actions_unlocked(nav_id, zid, quiet=True)
                    if not actions:
                        continue
                    add_next = self._pick_action(actions, "play_next", strict=True)
                    if add_next is None:
                        log.warning("Roon no ofrece «Add Next» para %s", nav_id)
                        return
                    self._run_action_unlocked(nav_hierarchy, zid, add_next, quiet=True)
            except QobuzError as e:
                log.warning("Roon: no se pudo añadir una pista a continuación: %s", e)
        log.info("Roon: %d pistas detrás de la elegida", len(ids) - 1)

    # Palabras clave de cada acción de Roon (en inglés, español y catalán, según el idioma del Core)
    _ACTION_KEYWORDS = {
        "play_from_here": ("from here", "desde aquí", "des d'aquí"),
        "play_now": ("play now", "reproducir ahora", "reprodueix ara", "from here", "desde aquí"),
        "play_next": ("add next", "play next", "a continuación", "següent"),
        "queue": ("queue", "cola", "cua"),
    }

    @classmethod
    def _pick_action(cls, actions: list[dict[str, Any]], mode: str, strict: bool = False) -> dict[str, Any] | None:
        """Acción de Roon para `mode`. Sin `strict`, «play_from_here» admite también «Play Now»."""
        wanted = cls._ACTION_KEYWORDS.get(mode, cls._ACTION_KEYWORDS["play_now"])
        if mode == "play_from_here" and not strict:
            wanted = wanted + cls._ACTION_KEYWORDS["play_now"]
        for kw in wanted:
            chosen = next((a for a in actions if kw in (a.get("title") or "").lower()), None)
            if chosen:
                return chosen
        return None

    def _require_zone_id(self) -> str:
        zid = self.get_target_zone_id()
        if not zid:
            raise QobuzError(i18n.t("roon.err.zone_not_ready", name=self.player_name or "MyFlac"))
        return zid

    def _resolve_actions_unlocked(
        self, nav_id: str, zid: str, quiet: bool = False
    ) -> tuple[str, list[dict[str, Any]] | None]:
        """
        Navega hasta el elemento `nav_id` y devuelve (jerarquía, acciones reproducibles).
        Las acciones son None si el propio browse ya arrancó la reproducción (radio en vivo).
        """
        hierarchy, path = self._decode_nav_id(nav_id)
        nav_hierarchy = "browse" if (path and path[0] == "__search__") else hierarchy
        hdr, items = self._navigate_any_path_unlocked(hierarchy, "roon_play", path)
        # En radio en vivo, el propio browse a veces arranca la reproducción directamente
        if (hdr.get("action") == "none") or ((hdr.get("list") or {}).get("level") == 0 and not items):
            return nav_hierarchy, None

        if not items:
            raise QobuzError("No se encontraron acciones de reproducción para este elemento en Roon")

        # Bajar niveles envoltorio (p. ej. versión de álbum/pista en resultados de búsqueda + botón Play Album)
        # hasta llegar a los elementos `hint == "action"` (Play Now, Add Next, Queue…)
        for _ in range(3):
            if any(it.get("hint") == "action" and it.get("item_key") for it in items):
                break
            first = items[0] if items else None
            if not first or not first.get("item_key") or first.get("hint") not in ("list", "action_list"):
                break
            r_hdr = self._browse({
                "hierarchy": nav_hierarchy,
                "multi_session_key": "roon_play",
                "zone_or_output_id": zid,
                "item_key": first["item_key"],
            })
            if r_hdr.get("action") == "none":
                return nav_hierarchy, None
            cnt = int((r_hdr.get("list") or {}).get("count") or 0)
            items = self._load(nav_hierarchy, "roon_play", offset=0, count=min(max(cnt, 20), 50)) if cnt > 0 else []

        actions = [it for it in items if it.get("hint") == "action" and it.get("item_key")]
        if not actions:
            raise QobuzError("Roon no devolvió ninguna acción reproducible")
        if not quiet:
            log.debug("Acciones Roon disponibles: %s", [a.get("title") for a in actions])
        return nav_hierarchy, actions

    def _run_action_unlocked(self, nav_hierarchy: str, zid: str, action: dict[str, Any], quiet: bool = False):
        if not quiet:
            log.info("Ejecutando acción Roon '%s' sobre zona '%s'", action.get("title"), self.player_name)
        self._browse({
            "hierarchy": nav_hierarchy,
            "multi_session_key": "roon_play",
            "zone_or_output_id": zid,
            "item_key": action["item_key"],
        })

    def to_audio_track(self, q_track: QobuzTrack) -> AudioTrack:
        t = AudioTrack(
            filepath="",
            filename="roon_track.flac",
            title=q_track.title,
            artist=q_track.artist,
            album=q_track.album_title,
            album_artist=q_track.artist,
            track_number=q_track.track_number,
            duration=q_track.duration,
            sample_rate=q_track.sample_rate or 44100,
            bits_per_sample=q_track.bit_depth or 24,
            channels=2,
            format_name="Roon",
            cover_url=q_track.cover_url,
            is_stream=True,
        )
        t.stream_id = f"roon:{q_track.id}"
        if getattr(q_track, "album_id", ""):
            t._source_album_id = str(q_track.album_id)
        return t

    def is_favorite(self, _kind: str, _item_id: Any) -> bool:
        return False

    def set_favorite(self, _kind: str, _item_id: Any, _add: bool):
        pass

    def load_favorite_ids(self):
        pass


_roon_instance: RoonClient | None = None
_roon_lock = threading.Lock()


def get_roon_client() -> RoonClient:
    global _roon_instance
    with _roon_lock:
        if _roon_instance is None:
            _roon_instance = RoonClient()
        return _roon_instance
