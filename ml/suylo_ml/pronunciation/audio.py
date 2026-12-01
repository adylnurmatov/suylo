"""Audio preprocessing (section 7, step 1).

Browser recording (WebM/Opus, Ogg, MP4/AAC, WAV) → ffmpeg → 16 kHz mono float32,
peak normalization, leading/trailing silence trimming (Silero VAD if available,
energy-based VAD otherwise) and quality checks (P-5).
"""

from __future__ import annotations

import io
import shutil
import subprocess
import wave
from dataclasses import dataclass

import numpy as np

from ..errors import AudioError

SAMPLE_RATE = 16_000
MIN_DURATION_S = 0.5
MAX_DURATION_S = 10.0
MAX_INPUT_BYTES = 5 * 1024 * 1024
# Absolute level thresholds (dBFS) measured on the raw signal before normalization.
MIN_SPEECH_DBFS = -50.0
MIN_SNR_DB = 6.0


@dataclass
class AudioCheck:
    samples: np.ndarray       # float32 mono 16 kHz, trimmed and normalized
    duration_s: float
    speech_dbfs: float
    snr_db: float


def decode(data: bytes) -> np.ndarray:
    """Decode arbitrary browser audio into float32 mono 16 kHz."""
    if not data:
        raise AudioError("Пустая запись", code="audio_empty")
    if len(data) > MAX_INPUT_BYTES:
        raise AudioError("Файл слишком большой", code="audio_too_long")
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        try:
            return _decode_wav(data)
        except AudioError:
            raise
        except Exception:  # fall through to ffmpeg for unusual WAV encodings
            pass
    return _decode_ffmpeg(data)


def _decode_wav(data: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(data)) as w:
        sr, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if width == 2:
        x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 4:
        x = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    elif width == 1:
        x = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError("unsupported sample width")
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    if sr != SAMPLE_RATE:
        x = resample(x, sr, SAMPLE_RATE)
    return x.astype(np.float32)


def _decode_ffmpeg(data: bytes) -> np.ndarray:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AudioError("ffmpeg не установлен на сервере", code="audio_decode_failed")
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
           "-t", str(MAX_DURATION_S + 5), "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "pipe:1"]
    try:
        proc = subprocess.run(cmd, input=data, capture_output=True, timeout=15)
    except subprocess.TimeoutExpired as e:
        raise AudioError("Не удалось обработать запись", code="audio_decode_failed") from e
    if proc.returncode != 0 or not proc.stdout:
        raise AudioError("Запись повреждена или формат не поддерживается", code="audio_decode_failed")
    return np.frombuffer(proc.stdout, dtype="<i2").astype(np.float32) / 32768.0


def to_wav_bytes(x: np.ndarray, sr: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


def resample(x: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out or len(x) == 0:
        return x
    n_out = int(round(len(x) * sr_out / sr_in))
    t_in = np.arange(len(x)) / sr_in
    t_out = np.arange(n_out) / sr_out
    return np.interp(t_out, t_in, x).astype(np.float32)


def _dbfs(x: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(x)))) if len(x) else 0.0
    return 20 * np.log10(max(rms, 1e-10))


def frame_energy_db(x: np.ndarray, frame: int = 480, hop: int = 160) -> np.ndarray:
    if len(x) < frame:
        return np.array([_dbfs(x)])
    n = 1 + (len(x) - frame) // hop
    idx = np.arange(frame)[None, :] + hop * np.arange(n)[:, None]
    frames = x[idx]
    rms = np.sqrt(np.mean(frames**2, axis=1))
    return 20 * np.log10(np.maximum(rms, 1e-10))


class _SileroVAD:
    """Optional Silero VAD; loaded lazily, falls back to energy VAD if unavailable."""

    _model = None
    _failed = False

    @classmethod
    def speech_bounds(cls, x: np.ndarray) -> tuple[int, int] | None:
        if cls._failed:
            return None
        try:
            import torch  # noqa: F401

            if cls._model is None:
                from silero_vad import get_speech_timestamps, load_silero_vad  # type: ignore

                cls._model = (load_silero_vad(), get_speech_timestamps)
            model, get_ts = cls._model
            import torch

            ts = get_ts(torch.from_numpy(x), model, sampling_rate=SAMPLE_RATE)
            if not ts:
                return (0, 0)
            return ts[0]["start"], ts[-1]["end"]
        except Exception:
            cls._failed = True
            return None


def energy_vad_bounds(x: np.ndarray, hop: int = 160) -> tuple[int, int, float, float]:
    """Return (start, end, speech_db, noise_db) using an adaptive energy threshold."""
    e = frame_energy_db(x, hop=hop)
    noise_db = float(np.percentile(e, 10))
    peak_db = float(np.percentile(e, 95))
    thr = max(noise_db + 0.35 * (peak_db - noise_db), noise_db + 6)
    voiced = np.where(e > thr)[0]
    if len(voiced) == 0:  # flat energy: stationary noise (or silence)
        return 0, 0, peak_db, noise_db
    start = max(0, voiced[0] * hop - 1600)            # keep 100 ms margin
    end = min(len(x), voiced[-1] * hop + 480 + 1600)
    speech_db = float(np.mean(e[voiced]))
    return start, end, speech_db, noise_db


def preprocess(data: bytes | np.ndarray, *, use_silero: bool = True) -> AudioCheck:
    x = data if isinstance(data, np.ndarray) else decode(data)
    x = np.asarray(x, dtype=np.float32)
    if len(x) == 0 or float(np.max(np.abs(x))) < 1e-4:
        raise AudioError("Запись пустая или в ней только тишина", code="audio_silent")
    raw_duration = len(x) / SAMPLE_RATE
    if raw_duration > MAX_DURATION_S + 0.5:
        raise AudioError("Запись длиннее 10 секунд", code="audio_too_long",
                         details={"duration_s": round(raw_duration, 2)})

    start, end, speech_db, noise_db = energy_vad_bounds(x)
    if use_silero:
        b = _SileroVAD.speech_bounds(x)
        if b is not None:
            if b == (0, 0):
                raise AudioError("Речь не обнаружена", code="audio_silent")
            start, end = max(0, b[0] - 1600), min(len(x), b[1] + 1600)
    if end <= start:
        if speech_db > MIN_SPEECH_DBFS:
            raise AudioError("Слишком шумно — речь не слышна", code="audio_too_noisy")
        raise AudioError("Речь не обнаружена", code="audio_silent")
    if speech_db < MIN_SPEECH_DBFS:
        raise AudioError("Запись слишком тихая — говорите ближе к микрофону", code="audio_too_quiet",
                         details={"speech_dbfs": round(speech_db, 1)})
    snr = speech_db - noise_db
    trimmed = x[start:end]
    duration = len(trimmed) / SAMPLE_RATE
    if duration < MIN_DURATION_S:
        raise AudioError("Запись слишком короткая", code="audio_too_short",
                         details={"duration_s": round(duration, 2)})
    if snr < MIN_SNR_DB:
        raise AudioError("Слишком шумно — попробуйте в тихом месте", code="audio_too_noisy",
                         details={"snr_db": round(snr, 1)})
    peak = float(np.max(np.abs(trimmed)))
    trimmed = trimmed * (0.9 / peak) if peak > 0 else trimmed
    return AudioCheck(trimmed.astype(np.float32), duration, speech_db, snr)
