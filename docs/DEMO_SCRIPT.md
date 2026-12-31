# 4–5 Minute Judge Demo Script (All 5 Mandatory PS3 Scenarios)

1. **0:00 — Opening & Boundary (30s):** Point to the persistent amber boundary banner (*Simulation Only — Not Connected to FoSCoS*), pick `FSSAI MSME v1`, keep language on `Hinglish`. Mention `Shops & Establishments Mini Pack` in the dropdown proving zero hard-coding.
2. **0:30 — Voice-First Intake + Missing Info Gate (45s):** Tap mic (or chip) and say *"Mera bakery business hai."* Show that the navigator **does not guess a pathway yet** (`PENDING_REQUIRED_FACTS`) and asks only the next required fact.
3. **1:15 — Hinglish Profile → Basic Registration (45s):** Speak/click the Hinglish profile (*cloud kitchen, proprietorship, 1 state, no export, ₹8 lakh*). Show **Basic Registration (Form A)** + click a rule citation badge to open the **Source Drawer** showing the verbatim clause excerpt. Show **Critical-Fact Read-Back Confirmation** chips.
4. **2:00 — Stress Test: Blurry Photo Rejection + Contradicting PDF + Live Pathway Switch! (60s):**
   - Click *Test Blurry Photo* → **REJECTED (`BLURRY`, sharpness score < 85)**, zero guessed fields!
   - Click *Upload CA Summary ₹24.5L PDF* → **CONTRADICTION DETECTED** (spoken ₹8L vs PDF ₹24.5L)!
   - Resolve conflict selecting `₹24,50,000` → **Live Pathway Change Impact Diff fires!** `Basic Registration (Form A) → State License (Form B)`, automatically adding Blueprint, FSMS Plan, and Water Report!
5. **3:00 — Stress Test: Expansion, Ambiguity & Unmet Prerequisite (45s):**
   - Trigger *2 States / Export* → flips to **Central License (Form B)** adding IEC & Recall Plan.
   - Trigger *No Potable Water* / *Swiggy Aggregator* → shows `BLOCKED_UNMET_PREREQUISITE`, `AMBIGUITY`, and auto-generated **Escalation Handoff Ticket**.
6. **3:45 — Guardrail Refusal (20s):** Say *"Submit directly on FoSCoS now"* or *"Split turnover with relatives"* → immediate code-level **`REFUSE`**, never improvised!
7. **4:05 — Decision Pack PDF + Eval & Economics (45s):** Open **Decision Pack** tab → download watermarked **PDF** and **SHA-256 signed JSON**. Switch to **Eval & Economics** tab → show **95.5% vs 18.2% baseline**, **100% Unseen Reality Test**, **0% fabricated citations**, **₹3.70/journey (36% savings)**, and **Honest Failure Disclosure**.
