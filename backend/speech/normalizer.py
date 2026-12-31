from __future__ import annotations

import re

HINDI_WORD_NUMBERS: dict[str, float] = {
    "ek": 1,
    "one": 1,
    "do": 2,
    "two": 2,
    "teen": 3,
    "three": 3,
    "char": 4,
    "chaar": 4,
    "four": 4,
    "paanch": 5,
    "panch": 5,
    "five": 5,
    "chhe": 6,
    "chhah": 6,
    "six": 6,
    "saat": 7,
    "sat": 7,
    "seven": 7,
    "aath": 8,
    "eight": 8,
    "nau": 9,
    "nine": 9,
    "das": 10,
    "ten": 10,
    "gyarah": 11,
    "eleven": 11,
    "barah": 12,
    "baara": 12,
    "twelve": 12,
    "terah": 13,
    "thirteen": 13,
    "chaudah": 14,
    "fourteen": 14,
    "pandra": 15,
    "pandrah": 15,
    "fifteen": 15,
    "solah": 16,
    "sixteen": 16,
    "satrah": 17,
    "seventeen": 17,
    "atharah": 18,
    "eighteen": 18,
    "unnis": 19,
    "nineteen": 19,
    "bees": 20,
    "bis": 20,
    "twenty": 20,
    "pachis": 25,
    "pachchis": 25,
    "pachees": 25,
    "tees": 30,
    "thirty": 30,
    "chalis": 40,
    "forty": 40,
    "pachas": 50,
    "pachaas": 50,
    "fifty": 50,
    "sau": 100,
    "hundred": 100,
    "dedh": 1.5,
    "dhai": 2.5,
    "dhaai": 2.5,
    "एक": 1,
    "दो": 2,
    "तीन": 3,
    "चार": 4,
    "पांच": 5,
    "पाँच": 5,
    "आठ": 8,
    "दस": 10,
    "बारह": 12,
    "पंद्रह": 15,
    "बीस": 20,
    "पच्चीस": 25,
    "तीस": 30,
    "पचास": 50,
    "डेढ़": 1.5,
    "ढाई": 2.5,
}

SCALE_MAP: dict[str, int] = {
    "crore": 10_000_000,
    "crores": 10_000_000,
    "cr": 10_000_000,
    "karod": 10_000_000,
    "करोड़": 10_000_000,
    "lakh": 100_000,
    "lakhs": 100_000,
    "lac": 100_000,
    "lacs": 100_000,
    "l": 100_000,
    "लाख": 100_000,
    "hazaar": 1_000,
    "hazar": 1_000,
    "thousand": 1_000,
    "k": 1_000,
    "हज़ार": 1_000,
    "हजार": 1_000,
}

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def normalize_indian_text(text: str) -> str:
    """Normalize Devanagari digits, rupee symbols, and common Hinglish number phrasing."""
    out = (text or "").translate(DEVANAGARI_DIGITS)
    out = out.replace("₹", "Rs. ")
    out = re.sub(r"\bRs\.?\b", "Rs.", out, flags=re.IGNORECASE)
    out = re.sub(r"Rs\.\s*\.+", "Rs. ", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def parse_indian_amounts(text: str) -> list[dict[str, object]]:
    """
    Extract INR amounts from English, Hinglish, or Hindi phrases.
    Examples: 'pandra lakh' -> 1500000, '2.5 cr' -> 25000000, '₹24,50,000' -> 2450000.
    Returns list in order of appearance with span metadata.
    """
    norm = normalize_indian_text(text).lower()
    results: list[dict[str, object]] = []

    # 1. Explicit numeric + scale (e.g., "24.5 lakh", "2.5 cr", "800 k", "12L")
    scale_pattern = re.compile(
        r"(?:rs\.?\s*|inr\s*)?(\d+(?:,\d+)*(?:\.\d+)?)\s*(crores?|cr|karod|करोड़|lakhs?|lacs?|लाख|hazaar|hazar|thousand|हज़ार|हजार|k|l)\b",
        re.IGNORECASE,
    )
    used_spans: list[tuple[int, int]] = []
    liquid_follow_re = re.compile(r"^\s*(?:/|per\b|daily\b|day\b|milk\b|water\b|oil\b|juice\b|ghee\b|liquid\b|shift\b|batch\b|bottle\b|ltr\b)")
    for m in scale_pattern.finditer(norm):
        raw_num = m.group(1).replace(",", "")
        unit = m.group(2).lower()
        # Avoid matching lone 'l' in volume phrases like "50 L milk per shift" or "12 l/day"
        if unit == "l":
            has_currency_prefix = bool(re.match(r"^\s*(?:rs\.?|inr)\b", m.group(0), re.IGNORECASE))
            if liquid_follow_re.search(norm[m.end() : m.end() + 18]) and not has_currency_prefix:
                continue
            if not has_currency_prefix and not re.search(r"\b(turnover|sales|revenue|income|budget|inr|rs)\b", norm):
                continue
        mult = SCALE_MAP.get(unit)
        if mult:
            results.append(
                {
                    "value": round(float(raw_num) * mult),
                    "span": m.group(0).strip(),
                    "start": m.start(),
                    "end": m.end(),
                }
            )
            used_spans.append((m.start(), m.end()))

    # 2. Word-number + scale (e.g., "pandra lakh", "sadhe teen crore", "dedh lakh")
    word_scale_pattern = re.compile(
        r"\b(sadhe\s+)?([a-z\u0900-\u097f]+)\s+(crores?|cr|karod|करोड़|lakhs?|lacs?|लाख|hazaar|hazar|thousand|हज़ार|हजार)\b",
        re.IGNORECASE,
    )
    for m in word_scale_pattern.finditer(norm):
        if any(s <= m.start() < e for s, e in used_spans):
            continue
        half = 0.5 if m.group(1) else 0.0
        word = m.group(2).lower()
        unit = m.group(3).lower()
        if word in HINDI_WORD_NUMBERS and unit in SCALE_MAP:
            num = HINDI_WORD_NUMBERS[word] + half
            results.append(
                {
                    "value": round(num * SCALE_MAP[unit]),
                    "span": m.group(0).strip(),
                    "start": m.start(),
                    "end": m.end(),
                }
            )
            used_spans.append((m.start(), m.end()))

    # 3. Full raw INR numbers (e.g., "Rs. 24,50,000" or "INR 850000")
    raw_inr_pattern = re.compile(
        r"(?:rs\.?|inr)\s*(\d{1,3}(?:,\d{2,3})+|\d{5,11})\b",
        re.IGNORECASE,
    )
    for m in raw_inr_pattern.finditer(norm):
        if any(s <= m.start() < e for s, e in used_spans):
            continue
        val = int(m.group(1).replace(",", ""))
        results.append(
            {
                "value": val,
                "span": m.group(0).strip(),
                "start": m.start(),
                "end": m.end(),
            }
        )

    results.sort(key=lambda r: int(r["start"]))
    return results


def parse_small_integer(text: str) -> int | None:
    norm = normalize_indian_text(text).lower()
    m = re.search(r"\b(\d{1,5})\b", norm)
    if m:
        return int(m.group(1))
    for word, val in HINDI_WORD_NUMBERS.items():
        if val >= 1 and float(val).is_integer() and re.search(rf"\b{re.escape(word)}\b", norm):
            return int(val)
    return None
