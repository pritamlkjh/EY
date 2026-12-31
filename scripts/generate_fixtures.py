"""Generate genuine binary PDF, PNG (clean/blurry/dark), and WAV (clean/noisy/quiet) fixtures for testing & demo."""
from __future__ import annotations

import io
import math
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def _make_pdf(path: Path, title: str, lines: list[str]) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(50, 790, title)
    c.setFont("Helvetica", 10)
    c.drawString(50, 770, "SYNTHETIC DEMO DOCUMENT — FICTIONAL MSME DATA ONLY (EY TECHATHON 7.0)")
    c.line(50, 760, 545, 760)
    y = 735
    c.setFont("Helvetica", 11)
    for ln in lines:
        c.drawString(50, y, ln)
        y -= 20
    c.save()


def _make_doc_image(path: Path, title: str, body: list[str], blur: float = 0.0, dark: bool = False) -> None:
    img = Image.new("RGB", (800, 560), (35, 35, 38) if dark else (248, 246, 240))
    draw = ImageDraw.Draw(img)
    fg = (58, 58, 62) if dark else (22, 32, 42)
    draw.rectangle([40, 40, 760, 520], outline=fg, width=3)
    draw.text((70, 70), title, fill=fg)
    y = 125
    for line in body:
        draw.text((70, y), line, fill=fg)
        y += 38
    if blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur))
    img.save(path)


def _make_wav(path: Path, duration_sec: float = 2.0, sr: int = 16000, sig_amp: float = 0.45, noise_amp: float = 0.01) -> None:
    rng = np.random.default_rng(42)
    t = np.linspace(0, duration_sec, int(sr * duration_sec), endpoint=False)
    # Modulated speech-like envelope (active segments + pauses)
    env = ((np.sin(2 * math.pi * 1.4 * t) > -0.2).astype(np.float32))
    signal = sig_amp * env * (0.6 * np.sin(2 * math.pi * 220 * t) + 0.4 * np.sin(2 * math.pi * 440 * t))
    noise = rng.normal(0.0, noise_amp, size=signal.shape).astype(np.float32)
    pcm = np.clip(signal + noise, -1.0, 1.0)
    int16 = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(int16.tobytes())


def main() -> None:
    docs = Path("eval/datasets/docs")
    audio = Path("eval/datasets/audio")
    docs.mkdir(parents=True, exist_ok=True)
    audio.mkdir(parents=True, exist_ok=True)

    _make_pdf(
        docs / "turnover_ca_summary_24_5L.pdf",
        "CA Provisional Turnover Summary — FY 2025-26",
        [
            "Entity Name: Annapurna Masala & Tiffin Co.",
            "Entity Structure: Partnership Firm",
            "Primary Operations: Pune, Maharashtra",
            "Operating States: 1",
            "Annual Turnover / Gross Receipts: Rs. 24,50,000",
            "Note: Exceeds Rs. 12 lakh petty threshold (triggers State License Form B).",
            "Synthetic Sample — Not an official tax filing.",
        ],
    )
    _make_pdf(
        docs / "turnover_ca_summary_8L.pdf",
        "Self-Declared Sales Ledger — FY 2025-26",
        [
            "Entity Name: Annapurna Masala & Tiffin Co.",
            "Entity Structure: Proprietorship",
            "Operating States: 1",
            "Annual Turnover: Rs. 8,00,000",
        ],
    )
    _make_pdf(
        docs / "rent_agreement_valid.pdf",
        "Registered Leave & License Premises Proof",
        [
            "Premises Address: Unit 4, Hadapsar Industrial Lane, Pune, Maharashtra",
            "Tenant: Annapurna Masala & Tiffin Co.",
            "Rent Agreement Status: Valid through Dec 2028",
            "Owner NOC for Food Business: Attached and Signed",
        ],
    )
    _make_pdf(
        docs / "rent_agreement_no_noc.pdf",
        "Draft Lease Summary (Incomplete)",
        [
            "Premises Address: Unit 9, Warje, Pune",
            "Rent Agreement: Expired lease and missing NOC from owner",
        ],
    )
    _make_pdf(
        docs / "water_lab_report_fail.pdf",
        "Municipal Water Test Summary (Illustrative)",
        [
            "Sample Source: Kitchen Borewell Tap — Hadapsar Unit",
            "Water Test Result: Non-potable — Coliform positive, unfit for drinking",
            "Action Required: Remediation and NABL re-test mandatory.",
        ],
    )
    _make_pdf(
        docs / "export_iec_certificate.pdf",
        "DGFT Import Export Code (Sample)",
        [
            "Entity: Annapurna Masala & Tiffin Co.",
            "DGFT IEC: SAMPLE-IEC-092341",
            "Status: Active for spice exports to UAE",
            "Operating States: 2 (Maharashtra, Karnataka)",
        ],
    )

    _make_doc_image(
        docs / "premises_photo_blurry.png",
        "PREMISES PROOF — BLURRED SAMPLE",
        ["Rent Agreement: Unit 4 Pune", "Annual Turnover: Rs. 24,50,000", "Unreadable camera shake test"],
        blur=7.5,
    )
    _make_doc_image(
        docs / "premises_photo_dark.png",
        "PREMISES PROOF — UNDEREXPOSED SAMPLE",
        ["Rent Agreement: Unit 4 Pune", "Low lighting test"],
        dark=True,
    )
    _make_doc_image(
        docs / "kitchen_layout_clear.png",
        "UNIT BLUEPRINT / LAYOUT PLAN — CLEAR SAMPLE",
        [
            "Kitchen Zone: 450 sq ft | Cold Storage: 120 sq ft",
            "Dry Spice Packing Zone: 200 sq ft",
            "Potable Water Filter Point: Zone B",
            "Waste Segregation Bin: Exterior Rear",
        ],
    )

    _make_wav(audio / "clean_speech_sample.wav", duration_sec=2.0, sig_amp=0.45, noise_amp=0.008)
    _make_wav(audio / "noisy_street_low_snr.wav", duration_sec=2.0, sig_amp=0.14, noise_amp=0.09)
    _make_wav(audio / "too_quiet_sample.wav", duration_sec=1.5, sig_amp=0.004, noise_amp=0.001)
    _make_wav(audio / "clipped_loud_sample.wav", duration_sec=1.5, sig_amp=1.35, noise_amp=0.02)

    print(f"Generated {len(list(docs.iterdir()))} doc fixtures and {len(list(audio.iterdir()))} audio fixtures.")


if __name__ == "__main__":
    main()
