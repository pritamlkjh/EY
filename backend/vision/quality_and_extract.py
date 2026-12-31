from __future__ import annotations

import io
import re
from typing import Any

import numpy as np
from PIL import Image
from pypdf import PdfReader

from backend.speech.normalizer import normalize_indian_text, parse_indian_amounts


def assess_image_quality(image_bytes: bytes) -> dict[str, Any]:
    """
    Deterministic image readability gate using discrete Laplacian variance (blur),
    mean luminance (dark/overexposed), glare fraction, and pixel resolution.
    """
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("L")
    except Exception:
        return {
            "quality_status": "UNSUPPORTED_FORMAT",
            "metrics": {},
            "retake_reason": "Image file could not be decoded. Upload a valid PNG or JPG.",
        }

    w, h = img.size
    if min(w, h) < 280:
        return {
            "quality_status": "LOW_RES",
            "metrics": {"width": w, "height": h},
            "retake_reason": f"Image resolution is too low ({w}x{h}px). Capture closer in higher resolution.",
        }

    arr = np.asarray(img, dtype=np.float32)

    # Resize down slightly for consistent Laplacian scale across camera sizes
    if max(w, h) > 1024:
        scale = 1024.0 / float(max(w, h))
        img_scaled = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
        arr = np.asarray(img_scaled, dtype=np.float32)

    # Discrete 3x3 Laplacian kernel via numpy slicing
    lap = (
        -4.0 * arr[1:-1, 1:-1]
        + arr[:-2, 1:-1]
        + arr[2:, 1:-1]
        + arr[1:-1, :-2]
        + arr[1:-1, 2:]
    )
    blur_score = float(np.var(lap))
    brightness = float(np.mean(arr))
    glare_ratio = float(np.mean(arr >= 248.0))
    contrast = float(np.std(arr))

    metrics = {
        "width": w,
        "height": h,
        "blur_variance": round(blur_score, 1),
        "mean_brightness": round(brightness, 1),
        "contrast_std": round(contrast, 1),
        "glare_ratio": round(glare_ratio, 3),
    }

    if brightness < 42.0:
        return {
            "quality_status": "DARK",
            "metrics": metrics,
            "retake_reason": f"Image is too dark (brightness {brightness:.0f}/255). Retake in better lighting.",
        }
    if glare_ratio > 0.32 and contrast < 48.0:
        return {
            "quality_status": "GLARE",
            "metrics": metrics,
            "retake_reason": f"Heavy glare/washout detected ({glare_ratio*100:.0f}% saturated). Tilt document away from flash.",
        }
    if blur_score < 85.0:
        return {
            "quality_status": "BLURRY",
            "metrics": metrics,
            "retake_reason": f"Image appears blurry (sharpness score {blur_score:.1f} < 85). Hold steady and retake before extraction.",
        }

    return {
        "quality_status": "READABLE",
        "metrics": metrics,
        "retake_reason": "",
    }


def extract_document_text(file_bytes: bytes, file_name: str, mime_type: str) -> tuple[str, dict[str, Any]]:
    """Extract text and quality status from PDF, TXT/MD, or Image."""
    low_name = file_name.lower()
    if low_name.endswith(".pdf") or mime_type == "application/pdf":
        try:
            reader = PdfReader(io.BytesIO(file_bytes))
            pages_text = []
            for idx, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages_text.append(f"[Page {idx}] {txt}")
            joined = "\n".join(pages_text).strip()
            if len(joined) < 12:
                return "", {
                    "quality_status": "UNREADABLE",
                    "metrics": {"pages": len(reader.pages), "chars": len(joined)},
                    "retake_reason": "PDF contains no selectable text (likely a blank or low-quality scan). Upload a text PDF or clear photo.",
                }
            return joined, {
                "quality_status": "READABLE",
                "metrics": {"pages": len(reader.pages), "chars": len(joined)},
                "retake_reason": "",
            }
        except Exception as exc:
            return "", {
                "quality_status": "UNREADABLE",
                "metrics": {},
                "retake_reason": f"PDF parsing failed: {exc}",
            }

    if low_name.endswith((".txt", ".md", ".csv")) or mime_type.startswith("text/"):
        text = file_bytes.decode("utf-8", errors="replace").strip()
        if len(text) < 8:
            return "", {
                "quality_status": "UNREADABLE",
                "metrics": {"chars": len(text)},
                "retake_reason": "Document text is empty or too short.",
            }
        return text, {"quality_status": "READABLE", "metrics": {"chars": len(text)}, "retake_reason": ""}

    # Image upload — run blur/glare/exposure gate BEFORE trusting any extraction
    q = assess_image_quality(file_bytes)
    if q["quality_status"] != "READABLE":
        return "", q

    # Check if optional local OCR (pytesseract) exists; otherwise return readable metadata honestly
    try:
        import pytesseract

        img = Image.open(io.BytesIO(file_bytes))
        ocr_text = pytesseract.image_to_string(img).strip()
        if ocr_text:
            return ocr_text, q
    except Exception:
        pass

    return "", {
        **q,
        "ocr_note": "Image passed readability checks (sharpness/lighting/glare). Live OCR/VLM key not configured; text extraction requires PDF/text or GEMINI_API_KEY.",
    }


def extract_facts_from_doc_text(text: str, doc_type: str = "") -> list[dict[str, Any]]:
    """Extract grounded MSME fields from verified document text with verbatim line excerpts."""
    if not text:
        return []
    extracted: list[dict[str, Any]] = []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    for line_no, line in enumerate(lines, start=1):
        norm = normalize_indian_text(line)
        low = norm.lower()

        # Turnover extraction
        if any(kw in low for kw in ["turnover", "gross receipts", "annual sales", "total revenue", "total sales"]):
            amounts = parse_indian_amounts(norm)
            if amounts:
                extracted.append(
                    {
                        "fact_key": "annual_turnover_inr",
                        "value": int(amounts[-1]["value"]),
                        "verbatim_excerpt": line[:200],
                        "location": f"line {line_no}",
                        "confidence": 0.94,
                    }
                )

        # Operating states count
        m_states = re.search(r"(?:operating states|states covered|states)\s*[:=-]?\s*(\d+)", low)
        if m_states:
            extracted.append(
                {
                    "fact_key": "operating_states_count",
                    "value": int(m_states.group(1)),
                    "verbatim_excerpt": line[:200],
                    "location": f"line {line_no}",
                    "confidence": 0.91,
                }
            )
        elif "multi-state" in low or "pan-india" in low or ("pune" in low and "bengaluru" in low) or ("maharashtra" in low and "karnataka" in low):
            extracted.append(
                {
                    "fact_key": "operating_states_count",
                    "value": 2,
                    "verbatim_excerpt": line[:200],
                    "location": f"line {line_no}",
                    "confidence": 0.86,
                }
            )

        # Import/export & IEC
        if any(kw in low for kw in ["import export code", "iec:", "export invoice", "dgft iec", "exports to"]):
            extracted.append(
                {
                    "fact_key": "has_import_export",
                    "value": True,
                    "verbatim_excerpt": line[:200],
                    "location": f"line {line_no}",
                    "confidence": 0.92,
                }
            )

        # Entity structure
        if "private limited" in low or "pvt ltd" in low or "pvt. ltd." in low:
            extracted.append(
                {
                    "fact_key": "entity_type",
                    "value": "pvt_ltd",
                    "verbatim_excerpt": line[:200],
                    "location": f"line {line_no}",
                    "confidence": 0.93,
                }
            )
        elif "llp" in low or "limited liability partnership" in low:
            extracted.append(
                {
                    "fact_key": "entity_type",
                    "value": "llp",
                    "verbatim_excerpt": line[:200],
                    "location": f"line {line_no}",
                    "confidence": 0.92,
                }
            )
        elif "partnership" in low:
            extracted.append(
                {
                    "fact_key": "entity_type",
                    "value": "partnership",
                    "verbatim_excerpt": line[:200],
                    "location": f"line {line_no}",
                    "confidence": 0.9,
                }
            )
        elif "proprietorship" in low or "sole proprietor" in low:
            extracted.append(
                {
                    "fact_key": "entity_type",
                    "value": "proprietorship",
                    "verbatim_excerpt": line[:200],
                    "location": f"line {line_no}",
                    "confidence": 0.9,
                }
            )

        # Potable water check from lab report (strict word boundaries — avoid 'passport'/'passed')
        if doc_type == "water_report" or "water test" in low or "potable" in low:
            if re.search(r"\b(non-potable|unfit for drinking|e\.?\s*coli detected|coliform positive|fail(?:ed)?)\b", low):
                extracted.append(
                    {
                        "fact_key": "potable_water_available",
                        "value": False,
                        "verbatim_excerpt": line[:200],
                        "location": f"line {line_no}",
                        "confidence": 0.95,
                    }
                )
            elif re.search(r"(?:\bpotable\s*:\s*yes\b|\bfit for drinking\b|\bis\s*10500\s*compliant\b|\bresult\s*[:=-]?\s*pass\b)", low):
                extracted.append(
                    {
                        "fact_key": "potable_water_available",
                        "value": True,
                        "verbatim_excerpt": line[:200],
                        "location": f"line {line_no}",
                        "confidence": 0.91,
                    }
                )

    # Premises proof check at document level so a clean header line never overrides an expired/missing-NOC line
    full_low = normalize_indian_text(text).lower()
    is_premises_doc = doc_type == "premises_proof" or bool(
        re.search(r"\b(rent agreement|lease deed|leave\s*&\s*license|sale deed|electricity bill)\b", full_low)
    )
    if is_premises_doc:
        bad_match = re.search(
            r"(?<!not\s)\b(expired|no noc|missing noc|without noc|owner refused noc|cancelled lease|invalid lease)\b",
            full_low,
        )
        if bad_match:
            bad_line_no, bad_line = next(
                ((i, ln) for i, ln in enumerate(lines, start=1) if bad_match.group(1) in normalize_indian_text(ln).lower()),
                (1, bad_match.group(0)),
            )
            extracted.append(
                {
                    "fact_key": "has_valid_premises_proof",
                    "value": False,
                    "verbatim_excerpt": bad_line[:200],
                    "location": f"line {bad_line_no}",
                    "confidence": 0.95,
                }
            )
        elif re.search(r"\b(valid|attached and signed|registered|active|not expired|noc\s*:\s*attached)\b", full_low):
            extracted.append(
                {
                    "fact_key": "has_valid_premises_proof",
                    "value": True,
                    "verbatim_excerpt": lines[0][:200],
                    "location": "document",
                    "confidence": 0.90,
                }
            )

    # Deduplicate keeping highest confidence per fact_key (False warnings at 0.95 beat generic 0.90)
    best: dict[str, dict[str, Any]] = {}
    for item in extracted:
        k = item["fact_key"]
        if k not in best or item["confidence"] > best[k]["confidence"]:
            best[k] = item
    return list(best.values())
