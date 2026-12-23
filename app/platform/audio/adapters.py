"""Adaptadores de áudio (Whisper STT + Piper TTS), carregados sob demanda.

Cada recurso é carregado apenas quando é usado: transcrever carrega só o
Whisper; sintetizar carrega só a voz Piper do idioma pedido. Assim quem usa
somente texto não baixa o Whisper nem precisa ter as vozes instaladas.
"""

import base64
import io
import threading
import wave
from collections import OrderedDict

import ctranslate2
import numpy as np
from faster_whisper import WhisperModel
from piper import PiperVoice
from piper.config import SynthesisConfig

from app.config import get_settings

VOICE_FILES = {
    "en": "en_US-lessac-medium.onnx",
    "es": "es_ES-davefx-medium.onnx",
}

_whisper_model = None
_voices: dict = {}
_whisper_lock = threading.Lock()
_voices_lock = threading.Lock()

_TTS_CACHE_MAX = 128
_tts_cache: OrderedDict[tuple, str] = OrderedDict()
_tts_cache_lock = threading.Lock()

device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
compute_type = "float16" if device == "cuda" else "int8"


def voice_path(lang_code: str):
    settings = get_settings()
    filename = VOICE_FILES.get(lang_code)
    if filename is None:
        raise FileNotFoundError(f"Voz Piper não configurada para '{lang_code}'.")
    return settings.voices_dir / filename


def voices_available() -> dict[str, bool]:
    return {lang: voice_path(lang).exists() for lang in VOICE_FILES}


def _get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        with _whisper_lock:
            if _whisper_model is None:
                settings = get_settings()
                print(
                    f"[Audio] Carregando Whisper ('{settings.whisper_model}' em {device.upper()})..."
                )
                _whisper_model = WhisperModel(
                    settings.whisper_model, device=device, compute_type=compute_type
                )
    return _whisper_model


def _get_voice(lang_code: str):
    if lang_code not in _voices:
        with _voices_lock:
            if lang_code not in _voices:
                path = voice_path(lang_code)
                if not path.exists():
                    raise FileNotFoundError(
                        f"Voz Piper ausente para '{lang_code}': {path.name}. "
                        "Baixe as vozes (veja o README) ou rode scripts/setup.py."
                    )
                print(f"[Audio] Carregando voz Piper '{path.name}'...")
                _voices[lang_code] = PiperVoice.load(str(path))
    return _voices[lang_code]


class WhisperSpeechToText:
    def transcribe(self, file_path: str, lang_code: str) -> str:
        model = _get_whisper_model()
        with wave.open(file_path, "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            audio_np = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        segments, _ = model.transcribe(audio_np, language=lang_code, beam_size=5)
        return " ".join([seg.text for seg in segments]).strip()


class PiperTextToSpeech:
    def synthesize(self, text: str, lang_code: str, speed_scale: float) -> str:
        key = (lang_code, round(float(speed_scale), 3), text)
        with _tts_cache_lock:
            cached = _tts_cache.get(key)
            if cached is not None:
                _tts_cache.move_to_end(key)
                return cached
        voice = _get_voice(lang_code)
        syn_config = SynthesisConfig(length_scale=speed_scale)
        chunks = list(voice.synthesize(text, syn_config=syn_config))
        if not chunks:
            return ""
        sample_rate = chunks[0].sample_rate
        audio_data = np.concatenate([chunk.audio_int16_array for chunk in chunks])
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(audio_data.tobytes())
        result = base64.b64encode(buf.getvalue()).decode("utf-8")
        with _tts_cache_lock:
            _tts_cache[key] = result
            _tts_cache.move_to_end(key)
            while len(_tts_cache) > _TTS_CACHE_MAX:
                _tts_cache.popitem(last=False)
        return result
