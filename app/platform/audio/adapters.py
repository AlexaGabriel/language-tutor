"""Adaptadores de áudio (Whisper STT + Piper TTS), carregados sob demanda."""

import base64
import io
import wave

import ctranslate2
import numpy as np
from faster_whisper import WhisperModel
from piper import PiperVoice
from piper.config import SynthesisConfig

from app.config import get_settings

_whisper_model = None
_voices: dict = {}

device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
compute_type = "float16" if device == "cuda" else "int8"


def _ensure_audio_models() -> None:
    global _whisper_model, _voices
    settings = get_settings()
    if _whisper_model is None:
        print(f"[Audio] Carregando Whisper ('{settings.whisper_model}' em {device.upper()}) e Piper TTS...")
        _whisper_model = WhisperModel(settings.whisper_model, device=device, compute_type=compute_type)
    if not _voices:
        _voices = {
            "en": PiperVoice.load(str(settings.voices_dir / "en_US-lessac-medium.onnx")),
            "es": PiperVoice.load(str(settings.voices_dir / "es_ES-davefx-medium.onnx")),
        }


class WhisperSpeechToText:
    def transcribe(self, file_path: str, lang_code: str) -> str:
        _ensure_audio_models()
        with wave.open(file_path, "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            audio_np = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        segments, _ = _whisper_model.transcribe(audio_np, language=lang_code, beam_size=5)
        return " ".join([seg.text for seg in segments]).strip()


class PiperTextToSpeech:
    def synthesize(self, text: str, lang_code: str, speed_scale: float) -> str:
        _ensure_audio_models()
        voice = _voices[lang_code]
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
        return base64.b64encode(buf.getvalue()).decode("utf-8")
