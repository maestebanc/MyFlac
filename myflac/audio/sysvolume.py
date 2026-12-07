"""
Sincronización bidireccional del volumen con el mezclador predeterminado del sistema
(PipeWire / PulseAudio vía libpulse) cuando la salida activa es «Predeterminado del sistema».

De este modo:
- El volumen interno del pipeline GStreamer permanece a 1.0 (sin doble atenuación).
- Mover el deslizador de MyFlac ajusta el volumen maestro del sistema.
- Cambiar el volumen del sistema (teclas multimedia, barra de GNOME, pactl/wpctl)
  actualiza al instante el deslizador de MyFlac.
- Al pasar a otro dispositivo o activar Bit-Perfect, MyFlac restaura su propio volumen.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import threading
import time
from typing import Callable

from gi.repository import GLib

from ..logger import get_logger

log = get_logger("audio.sysvolume")

_PA_CHANNELS_MAX = 32
_PA_VOLUME_NORM = 0x10000

_PA_CONTEXT_READY = 4
_PA_CONTEXT_FAILED = 5
_PA_CONTEXT_TERMINATED = 6

_PA_SUBSCRIPTION_MASK_SINK = 0x0001
_PA_SUBSCRIPTION_MASK_SERVER = 0x0080
_PA_SUBSCRIPTION_EVENT_FACILITY_MASK = 0x000F
_PA_SUBSCRIPTION_EVENT_TYPE_MASK = 0x0030
_PA_SUBSCRIPTION_EVENT_SINK = 0x0000
_PA_SUBSCRIPTION_EVENT_SERVER = 0x0007
_PA_SUBSCRIPTION_EVENT_CHANGE = 0x0010


class _pa_sample_spec(ctypes.Structure):
    _fields_ = [
        ("format", ctypes.c_int),
        ("rate", ctypes.c_uint32),
        ("channels", ctypes.c_uint8),
    ]


class _pa_channel_map(ctypes.Structure):
    _fields_ = [
        ("channels", ctypes.c_uint8),
        ("map", ctypes.c_int * _PA_CHANNELS_MAX),
    ]


class _pa_cvolume(ctypes.Structure):
    _fields_ = [
        ("channels", ctypes.c_uint8),
        ("values", ctypes.c_uint32 * _PA_CHANNELS_MAX),
    ]


class _pa_server_info(ctypes.Structure):
    _fields_ = [
        ("user_name", ctypes.c_char_p),
        ("host_name", ctypes.c_char_p),
        ("server_version", ctypes.c_char_p),
        ("server_name", ctypes.c_char_p),
        ("sample_spec", _pa_sample_spec),
        ("default_sink_name", ctypes.c_char_p),
        ("default_source_name", ctypes.c_char_p),
        ("cookie", ctypes.c_uint32),
        ("channel_map", _pa_channel_map),
    ]


class _pa_sink_info(ctypes.Structure):
    _fields_ = [
        ("name", ctypes.c_char_p),
        ("index", ctypes.c_uint32),
        ("description", ctypes.c_char_p),
        ("sample_spec", _pa_sample_spec),
        ("channel_map", _pa_channel_map),
        ("owner_module", ctypes.c_uint32),
        ("volume", _pa_cvolume),
        ("mute", ctypes.c_int),
    ]


_vp = ctypes.c_void_p
_STATE_CB = ctypes.CFUNCTYPE(None, _vp, _vp)
_SERVER_CB = ctypes.CFUNCTYPE(None, _vp, ctypes.POINTER(_pa_server_info), _vp)
_SINK_CB = ctypes.CFUNCTYPE(None, _vp, ctypes.POINTER(_pa_sink_info), ctypes.c_int, _vp)
_SUBSCRIBE_CB = ctypes.CFUNCTYPE(None, _vp, ctypes.c_int, ctypes.c_uint32, _vp)
_SUCCESS_CB = ctypes.CFUNCTYPE(None, _vp, ctypes.c_int, _vp)

_lib: ctypes.CDLL | None = None


def _pulse() -> ctypes.CDLL | None:
    global _lib
    if _lib is None:
        name = ctypes.util.find_library("pulse") or "libpulse.so.0"
        try:
            lib = ctypes.CDLL(name)
        except OSError as e:
            log.warning("libpulse no disponible para sincronizar volumen del sistema: %s", e)
            return None

        lib.pa_threaded_mainloop_new.restype = _vp
        lib.pa_threaded_mainloop_get_api.argtypes = [_vp]
        lib.pa_threaded_mainloop_get_api.restype = _vp
        lib.pa_threaded_mainloop_start.argtypes = [_vp]
        lib.pa_threaded_mainloop_start.restype = ctypes.c_int
        lib.pa_threaded_mainloop_lock.argtypes = [_vp]
        lib.pa_threaded_mainloop_unlock.argtypes = [_vp]
        lib.pa_threaded_mainloop_signal.argtypes = [_vp, ctypes.c_int]
        lib.pa_threaded_mainloop_wait.argtypes = [_vp]
        lib.pa_threaded_mainloop_stop.argtypes = [_vp]
        lib.pa_threaded_mainloop_free.argtypes = [_vp]

        lib.pa_context_new.argtypes = [_vp, ctypes.c_char_p]
        lib.pa_context_new.restype = _vp
        lib.pa_context_set_state_callback.argtypes = [_vp, _STATE_CB, _vp]
        lib.pa_context_set_subscribe_callback.argtypes = [_vp, _SUBSCRIBE_CB, _vp]
        lib.pa_context_subscribe.argtypes = [_vp, ctypes.c_int, _SUCCESS_CB, _vp]
        lib.pa_context_subscribe.restype = _vp
        lib.pa_context_connect.argtypes = [_vp, ctypes.c_char_p, ctypes.c_int, _vp]
        lib.pa_context_connect.restype = ctypes.c_int
        lib.pa_context_get_state.argtypes = [_vp]
        lib.pa_context_get_state.restype = ctypes.c_int
        lib.pa_context_get_server_info.argtypes = [_vp, _SERVER_CB, _vp]
        lib.pa_context_get_server_info.restype = _vp
        lib.pa_context_get_sink_info_by_name.argtypes = [_vp, ctypes.c_char_p, _SINK_CB, _vp]
        lib.pa_context_get_sink_info_by_name.restype = _vp
        lib.pa_context_get_sink_info_by_index.argtypes = [_vp, ctypes.c_uint32, _SINK_CB, _vp]
        lib.pa_context_get_sink_info_by_index.restype = _vp
        lib.pa_context_set_sink_volume_by_name.argtypes = [
            _vp, ctypes.c_char_p, ctypes.POINTER(_pa_cvolume), _SUCCESS_CB, _vp
        ]
        lib.pa_context_set_sink_volume_by_name.restype = _vp
        lib.pa_context_set_sink_mute_by_name.argtypes = [
            _vp, ctypes.c_char_p, ctypes.c_int, _SUCCESS_CB, _vp
        ]
        lib.pa_context_set_sink_mute_by_name.restype = _vp
        lib.pa_cvolume_avg.argtypes = [ctypes.POINTER(_pa_cvolume)]
        lib.pa_cvolume_avg.restype = ctypes.c_uint32
        lib.pa_operation_unref.argtypes = [_vp]
        lib.pa_context_disconnect.argtypes = [_vp]
        lib.pa_context_unref.argtypes = [_vp]

        _lib = lib
    return _lib


class SystemVolumeMonitor:
    """Sincroniza lectura, escritura y suscripción a eventos del sink predeterminado del sistema."""

    def __init__(self, on_external_change: Callable[[], None] | None = None):
        self._on_external_change = on_external_change
        self._lock = threading.Lock()
        self._lp: ctypes.CDLL | None = None
        self._ml: int | None = None
        self._ctx: int | None = None
        self._running = False
        self._ready = False

        self._sink_name: bytes | None = None
        self._sink_index: int | None = None
        self._channels: int = 2
        self._raw_volume: float | None = None
        self._muted: bool = False

        self._last_set_ts: float = 0.0
        self._last_set_vol: float = -1.0
        self._pending_notify = False

        # Mantener referencias vivas a los callbacks C mientras dure el contexto
        self._cb_state = _STATE_CB(self._on_state_cb)
        self._cb_server = _SERVER_CB(self._on_server_cb)
        self._cb_sink = _SINK_CB(self._on_sink_cb)
        self._cb_sub = _SUBSCRIBE_CB(self._on_subscribe_cb)
        self._cb_noop = _SUCCESS_CB(lambda *_args: None)

    def start(self) -> bool:
        """Conecta con PipeWire/PulseAudio y lee el volumen actual del sistema."""
        with self._lock:
            if self._running:
                return self._ready
            lp = _pulse()
            if lp is None:
                return False
            self._lp = lp
            ml = lp.pa_threaded_mainloop_new()
            if not ml:
                return False
            api = lp.pa_threaded_mainloop_get_api(ml)
            ctx = lp.pa_context_new(api, b"MyFlac")
            if not ctx:
                lp.pa_threaded_mainloop_free(ml)
                return False

            self._ml = ml
            self._ctx = ctx
            self._running = True
            self._ready = False
            self._sink_name = None
            self._sink_index = None
            self._raw_volume = None
            self._muted = False

            lp.pa_context_set_state_callback(ctx, self._cb_state, None)
            lp.pa_context_set_subscribe_callback(ctx, self._cb_sub, None)

            lp.pa_threaded_mainloop_lock(ml)
            try:
                if lp.pa_threaded_mainloop_start(ml) < 0:
                    raise RuntimeError("pa_threaded_mainloop_start falló")
                if lp.pa_context_connect(ctx, None, 0, None) < 0:
                    raise RuntimeError("pa_context_connect falló")

                # Espera breve (máx. ~350 ms) para disponer del volumen inicial al instante
                deadline = time.monotonic() + 0.35
                while self._running and time.monotonic() < deadline:
                    st = lp.pa_context_get_state(ctx)
                    if st == _PA_CONTEXT_READY:
                        self._ready = True
                        break
                    if st in (_PA_CONTEXT_FAILED, _PA_CONTEXT_TERMINATED):
                        break
                    lp.pa_threaded_mainloop_unlock(ml)
                    time.sleep(0.01)
                    lp.pa_threaded_mainloop_lock(ml)

                if self._ready:
                    op = lp.pa_context_get_server_info(ctx, self._cb_server, None)
                    if op:
                        lp.pa_operation_unref(op)
                    sub_op = lp.pa_context_subscribe(
                        ctx,
                        _PA_SUBSCRIPTION_MASK_SINK | _PA_SUBSCRIPTION_MASK_SERVER,
                        self._cb_noop,
                        None,
                    )
                    if sub_op:
                        lp.pa_operation_unref(sub_op)
                    # Esperar brevemente a recibir server_info + sink_info iniciales
                    deadline2 = time.monotonic() + 0.25
                    while self._running and self._raw_volume is None and time.monotonic() < deadline2:
                        lp.pa_threaded_mainloop_unlock(ml)
                        time.sleep(0.01)
                        lp.pa_threaded_mainloop_lock(ml)
            except Exception as e:
                log.warning("No se pudo iniciar sincronización de volumen del sistema: %s", e)
                lp.pa_threaded_mainloop_unlock(ml)
                self.stop()
                return False
            lp.pa_threaded_mainloop_unlock(ml)
            log.info("Sincronización con volumen del sistema activa (inicial=%.0f%%)",
                     (self.get_volume() or 0.0) * 100)
            return self._ready

    def stop(self):
        """Desconecta y libera el hilo de eventos de PulseAudio."""
        with self._lock:
            if not self._running and self._ml is None:
                return
            self._running = False
            self._ready = False
            lp = self._lp
            ml = self._ml
            ctx = self._ctx
            self._ml = None
            self._ctx = None
            self._sink_name = None
            self._sink_index = None
            self._raw_volume = None
            self._muted = False

        if lp and ml:
            lp.pa_threaded_mainloop_lock(ml)
            if ctx:
                lp.pa_context_set_state_callback(ctx, _STATE_CB(0), None)
                lp.pa_context_set_subscribe_callback(ctx, _SUBSCRIBE_CB(0), None)
                lp.pa_context_disconnect(ctx)
                lp.pa_context_unref(ctx)
            lp.pa_threaded_mainloop_unlock(ml)
            lp.pa_threaded_mainloop_stop(ml)
            lp.pa_threaded_mainloop_free(ml)

    def get_volume(self) -> float | None:
        if self._raw_volume is None:
            return None
        return 0.0 if self._muted else self._raw_volume

    def set_volume(self, vol: float):
        vol = max(0.0, min(1.0, float(vol)))
        lp = self._lp
        ml = self._ml
        ctx = self._ctx
        sink_name = self._sink_name
        if not self._running or not self._ready or not lp or not ml or not ctx or not sink_name:
            return

        self._raw_volume = vol
        if vol > 0.0:
            self._muted = False
        self._last_set_ts = time.monotonic()
        self._last_set_vol = vol

        cvol = _pa_cvolume()
        ch = max(1, min(_PA_CHANNELS_MAX, self._channels or 2))
        cvol.channels = ch
        pa_val = int(round(vol * _PA_VOLUME_NORM))
        for i in range(ch):
            cvol.values[i] = pa_val

        lp.pa_threaded_mainloop_lock(ml)
        try:
            if self._running and self._ctx:
                op = lp.pa_context_set_sink_volume_by_name(ctx, sink_name, ctypes.byref(cvol), self._cb_noop, None)
                if op:
                    lp.pa_operation_unref(op)
                if vol > 0.0:
                    op_m = lp.pa_context_set_sink_mute_by_name(ctx, sink_name, 0, self._cb_noop, None)
                    if op_m:
                        lp.pa_operation_unref(op_m)
        finally:
            lp.pa_threaded_mainloop_unlock(ml)

    # -------------------------------------------------------------------------
    # Callbacks internos (se ejecutan en el hilo del mainloop con el lock cogido)
    # -------------------------------------------------------------------------
    def _on_state_cb(self, ctx, _userdata):
        if not self._running or not self._lp:
            return
        st = self._lp.pa_context_get_state(ctx)
        if st == _PA_CONTEXT_READY:
            self._ready = True
            op = self._lp.pa_context_get_server_info(ctx, self._cb_server, None)
            if op:
                self._lp.pa_operation_unref(op)
            sub_op = self._lp.pa_context_subscribe(
                ctx,
                _PA_SUBSCRIPTION_MASK_SINK | _PA_SUBSCRIPTION_MASK_SERVER,
                self._cb_noop,
                None,
            )
            if sub_op:
                self._lp.pa_operation_unref(sub_op)
        elif st in (_PA_CONTEXT_FAILED, _PA_CONTEXT_TERMINATED):
            self._ready = False

    def _on_server_cb(self, ctx, info_ptr, _userdata):
        if not self._running or not info_ptr or not self._lp:
            return
        sink_name = info_ptr.contents.default_sink_name
        if sink_name:
            self._sink_name = sink_name
            op = self._lp.pa_context_get_sink_info_by_name(ctx, sink_name, self._cb_sink, None)
            if op:
                self._lp.pa_operation_unref(op)

    def _on_sink_cb(self, _ctx, info_ptr, eol, _userdata):
        if not self._running or eol != 0 or not info_ptr or not self._lp:
            return
        info = info_ptr.contents
        if self._sink_name and info.name and info.name != self._sink_name:
            return
        self._sink_index = info.index
        self._channels = max(1, min(_PA_CHANNELS_MAX, int(info.volume.channels or 2)))
        avg = self._lp.pa_cvolume_avg(ctypes.byref(info.volume))
        new_vol = max(0.0, min(1.0, avg / _PA_VOLUME_NORM))
        new_muted = bool(info.mute)

        effective_old = self.get_volume()
        self._raw_volume = new_vol
        self._muted = new_muted
        effective_new = self.get_volume()

        # Ignorar el eco inmediato de nuestro propio set_volume()
        if (time.monotonic() - self._last_set_ts) < 0.18 and abs((effective_new or 0.0) - self._last_set_vol) < 0.015:
            return
        if effective_old is not None and abs((effective_new or 0.0) - effective_old) < 0.005:
            return
        self._schedule_notify()

    def _on_subscribe_cb(self, ctx, event, idx, _userdata):
        if not self._running or not self._lp:
            return
        facility = event & _PA_SUBSCRIPTION_EVENT_FACILITY_MASK
        etype = event & _PA_SUBSCRIPTION_EVENT_TYPE_MASK
        if etype != _PA_SUBSCRIPTION_EVENT_CHANGE:
            return
        if facility == _PA_SUBSCRIPTION_EVENT_SERVER:
            op = self._lp.pa_context_get_server_info(ctx, self._cb_server, None)
            if op:
                self._lp.pa_operation_unref(op)
        elif facility == _PA_SUBSCRIPTION_EVENT_SINK:
            if self._sink_index is None or idx == self._sink_index:
                op = self._lp.pa_context_get_sink_info_by_index(ctx, idx, self._cb_sink, None)
                if op:
                    self._lp.pa_operation_unref(op)

    def _schedule_notify(self):
        if self._pending_notify or not self._on_external_change:
            return
        self._pending_notify = True

        def emit() -> bool:
            self._pending_notify = False
            if self._running and self._on_external_change:
                self._on_external_change()
            return False

        GLib.idle_add(emit)
