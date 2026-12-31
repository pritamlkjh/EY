from __future__ import annotations

import io
import os
import wave
from typing import Any

import numpy as np
from pydantic import BaseModel

from backend.speech.normalizer import normalize_indian_text


class AudioQualityReport(BaseModel):
    quality_status: str  # GOOD | NOISY_LOW_SNR | TOO_QUIET | CLIPPED | TOO_SHORT | UNKNOWN_FORMAT
    duration_sec: float = 0.0
    rms_energy: float = 0.0
    clipping_ratio: float = 0.0
    estimated_snr_db: float | None = None
    sample_rate: int = 0
    guidance_en: str = ""
    guidance_hi_en: str = ""


class SpeechTranscribeResponse(BaseModel):
    provider: str
    transcript: str
    normalized_text: str
    language_detected: str
    audio_quality: AudioQualityReport
    confidence: float
    cost_usd: float


def analyze_wav_quality(audio_bytes: bytes) -> AudioQualityReport:
    """Inspect PCM WAV bytes for silence, clipping, duration, and estimated SNR."""
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            sr = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
    except Exception:
        return AudioQualityReport(
            quality_status="UNKNOWN_FORMAT",
            guidance_en="Audio container could not be analyzed locally (browser WebM/Opus or compressed format). Transcript fallback remains available.",
            guidance_hi_en="Audio format locally analyze nahi ho saka. Aap transcript verify karke aage badh sakte hain.",
        )

    duration = n_frames / float(sr) if sr > 0 else 0.0
    if duration < 0.4:
        return AudioQualityReport(
            quality_status="TOO_SHORT",
            duration_sec=round(duration, 2),
            sample_rate=sr,
            guidance_en="Recording was too short. Hold the mic button and speak for at least 1 second.",
            guidance_hi_en="Recording bahut chhoti thi. Kam se kam 1 second bol kar dubara koshish karein.",
        )

    if sampwidth == 2:
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 1:
        samples = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 3:
        usable = (len(raw) // 3) * 3
        b = np.frombuffer(raw[:usable], dtype=np.uint8).reshape(-1, 3)
        int24 = (
            b[:, 0].astype(np.int32)
            | (b[:, 1].astype(np.int32) << 8)
            | (b[:, 2].astype(np.int32) << 16)
        )
        # Sign-extend 24-bit two's complement to int32
        int24 = np.where(int24 & 0x800000, int24 - 0x1000000, int24)
        samples = int24.astype(np.float32) / 8388608.0
    elif sampwidth == 4:
        usable = (len(raw) // 4) * 4
        samples = np.frombuffer(raw[:usable], dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        return AudioQualityReport(
            quality_status="UNKNOWN_FORMAT",
            duration_sec=round(duration, 2),
            sample_rate=sr,
            guidance_en=f"Unsupported WAV bit depth ({sampwidth * 8}-bit).",
            guidance_hi_en=f"Unsupported WAV bit depth ({sampwidth * 8}-bit).",
        )

    if len(samples) == 0:
        return AudioQualityReport(
            quality_status="TOO_SHORT",
            duration_sec=round(duration, 2),
            sample_rate=sr,
            guidance_en="Recording contained no audio samples.",
            guidance_hi_en="Recording mein koi audio samples nahi mile.",
        )

    if n_channels > 1:
        usable_ch = (len(samples) // n_channels) * n_channels
        samples = samples[:usable_ch].reshape(-1, n_channels).mean(axis=1)

    rms = float(np.sqrt(np.mean(samples**2) + 1e-12))
    clipping_ratio = float(np.mean(np.abs(samples) >= 0.98))

    # Frame-based SNR estimate (90th percentile energy vs 15th percentile noise floor)
    frame_size = max(160, int(sr * 0.03))
    n_blocks = len(samples) // frame_size
    if n_blocks >= 4:
        blocks = samples[: n_blocks * frame_size].reshape(n_blocks, frame_size)
        block_rms = np.sqrt(np.mean(blocks**2, axis=1) + 1e-12)
        sig_level = float(np.percentile(block_rms, 90))
        noise_level = float(np.percentile(block_rms, 15))
        snr_db = float(20.0 * np.log10(max(sig_level, 1e-6) / max(noise_level, 1e-6)))
    else:
        snr_db = None

    if rms < 0.012:
        return AudioQualityReport(
            quality_status="TOO_QUIET",
            duration_sec=round(duration, 2),
            rms_energy=round(rms, 4),
            clipping_ratio=round(clipping_ratio, 4),
            estimated_snr_db=round(snr_db, 1) if snr_db is not None else None,
            sample_rate=sr,
            guidance_en="Audio was too quiet. Please move closer to the microphone or tap the quick-reply chips.",
            guidance_hi_en="Awaaz bahut dheemi thi. Mic ke paas bolkar dubara try karein ya quick buttons dabayein.",
        )

    if clipping_ratio > 0.05:
        return AudioQualityReport(
            quality_status="CLIPPED",
            duration_sec=round(duration, 2),
            rms_energy=round(rms, 4),
            clipping_ratio=round(clipping_ratio, 4),
            estimated_snr_db=round(snr_db, 1) if snr_db is not None else None,
            sample_rate=sr,
            guidance_en="Audio appears distorted/clipped. Speak slightly softer or move back from the mic.",
            guidance_hi_en="Awaaz phat rahi hai (clipped). Thoda door se aur aaraam se bolein.",
        )

    if snr_db is not None and snr_db < 9.0:
        return AudioQualityReport(
            quality_status="NOISY_LOW_SNR",
            duration_sec=round(duration, 2),
            rms_energy=round(rms, 4),
            clipping_ratio=round(clipping_ratio, 4),
            estimated_snr_db=round(snr_db, 1),
            sample_rate=sr,
            guidance_en=f"Background noise detected (SNR ~{snr_db:.1f} dB). Please confirm any extracted amounts carefully.",
            guidance_hi_en=f"Background noise zyada hai (SNR ~{snr_db:.1f} dB). Kripya extracted numbers confirm zaroor karein.",
        )

    return AudioQualityReport(
        quality_status="GOOD",
        duration_sec=round(duration, 2),
        rms_energy=round(rms, 4),
        clipping_ratio=round(clipping_ratio, 4),
        estimated_snr_db=round(snr_db, 1) if snr_db is not None else None,
        sample_rate=sr,
        guidance_en="Audio signal is clear.",
        guidance_hi_en="Awaaz saaf hai.",
    )


def detect_language_mix(text: str) -> str:
    has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in text)
    hinglish_markers = {
        "mera", "meri", "hum", "hamara", "aap", "kya", "hai", "hain", "nahi",
        "karna", "karte", "lakh", "karod", "paani", "bechte", "banate", "kitna",
    }
    words = {w.strip(".,?!").lower() for w in text.split()}
    has_hinglish = bool(words.intersection(hinglish_markers))
    if has_devanagari:
        return "hi"
    if has_hinglish:
        return "hi-en"
    return "en"


def active_speech_provider() -> str:
    pref = os.getenv("SPEECH_PROVIDER", "auto").lower()
    if pref in {"sarvam", "auto"} and os.getenv("SARVAM_API_KEY"):
        return "sarvam_saaras_bulbul"
    return "local_browser_hybrid"


def transcribe_audio_bytes(
    audio_bytes: bytes,
    language_hint: str = "hi-en",
    client_transcript: str = "",
    file_name: str = "audio.wav",
    mime_type: str = "audio/wav",
) -> SpeechTranscribeResponse:
    quality = analyze_wav_quality(audio_bytes)
    provider = active_speech_provider()

    if provider == "sarvam_saaras_bulbul":
        # Live Sarvam AI hook — executed only when SARVAM_API_KEY is supplied in .env
        try:
            import httpx

            api_key = os.environ["SARVAM_API_KEY"]
            lang_code = "hi-IN" if language_hint.startswith("hi") else "en-IN"
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    "https://api.sarvam.ai/speech-to-text",
                    headers={"api-subscription-key": api_key},
                    files={"file": (file_name or "audio.wav", audio_bytes, mime_type or "audio/wav")},
                    data={"language_code": lang_code, "model": "saarika:v2.5"},
                )
                resp.raise_for_status()
                transcript = resp.json().get("transcript", "").strip()
                cost_usd = round((max(quality.duration_sec, 3.0) / 60.0) * 0.0058, 6)
                conf = 0.72 if quality.quality_status == "NOISY_LOW_SNR" else 0.91
                return SpeechTranscribeResponse(
                    provider="sarvam_saaras_bulbul",
                    transcript=transcript,
                    normalized_text=normalize_indian_text(transcript),
                    language_detected=detect_language_mix(transcript),
                    audio_quality=quality,
                    confidence=conf,
                    cost_usd=cost_usd,
                )
        except Exception:
            # Transparent fallback to local mode on network/API failure
            provider = "local_browser_hybrid_fallback"

    transcript = client_transcript.strip()
    conf = 0.0
    if transcript:
        conf = 0.62 if quality.quality_status in {"NOISY_LOW_SNR", "CLIPPED"} else 0.85

    return SpeechTranscribeResponse(
        provider=provider,
        transcript=transcript,
        normalized_text=normalize_indian_text(transcript),
        language_detected=detect_language_mix(transcript) if transcript else language_hint,
        audio_quality=quality,
        confidence=conf,
        cost_usd=0.0,
    )
