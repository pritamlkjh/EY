# Honest Failure Disclosure & Known Limitations

Consistent with EY Techathon 7.0's **Evidence & Evaluation (10%)** criterion, we explicitly disclose current failure modes, test boundaries, and mitigations:

### F01: Implicit Hinglish Range Without Verb
- **Example Input:** 'dus-barah ya shayad usse thoda upar'
- **Root Cause:** Local regex lexicon cannot resolve vague comparative Hindi ranges reliably without a live LLM/ASR+contextual model (e.g. Sarvam + Gemini).
- **Built-in Mitigation:** Flags LOW_CONFIDENCE and asks user to tap an explicit numeric confirmation chip.

### F02: Scanned Image PDF / Photo Without OCR Key
- **Example Input:** Clear photo of printed CA certificate uploaded in zero-key LOCAL_ENGINE mode
- **Root Cause:** Without Tesseract binary or GEMINI_API_KEY, local engine validates image sharpness/lighting/glare cleanly but does not invent OCR text.
- **Built-in Mitigation:** Transparently informs user and accepts text-PDF or live VLM key via .env.

### F03: Heavy Overlapping Street Noise (< 6 dB SNR)
- **Example Input:** noisy_street_low_snr.wav — continuous traffic/market noise
- **Root Cause:** High noise floor degrades ASR word accuracy even with Indian-tuned models.
- **Built-in Mitigation:** SNR detector triggers NOISY_LOW_SNR alert and forces mandatory tap-chip read-back confirmation.

### Benchmark Honesty Note
- **`S05` conservative stop:** *"Dry spice export business..."* stays `PENDING_REQUIRED_FACTS` because it omits `activity_type` (`manufacturing` vs `packaged_retail_trading`).
- Audio fixtures in `eval/datasets/audio/` validate the deterministic WAV SNR/clipping/quiet quality gate. Before final stage judging, teams must supplement these with **real human-recorded noisy Hinglish/regional-language speech** scored with WER/CER against a live Indian ASR provider (`SARVAM_API_KEY` or Bhashini).
- Regulatory thresholds in `packs/fssai_msme_v1/` are an **illustrative reference snapshot** — always swap in the organizer-approved official pack before final evaluation.
