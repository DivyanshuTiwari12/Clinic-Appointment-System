---
name: rule-chatbot
description: Rules, entity extraction and intent precedence for the 100% local rule-based chatbot engine in chatbot/engine.py.
---
# Rule-Based Chatbot Engine Rules

## Core Constraints
- 100% local Python + Django ORM queries. NEVER use external LLM APIs.
- Return `{"reply": str, "booking_url": str | None}` from `chatbot/engine.py`.
- Build every reply from database data; never hardcode doctors, fees, treatments or slots.
- Match keywords ONLY with case-insensitive word-boundary regex (`re.search(r'\b...\b', text, re.I)`), never raw substrings. Allow plurals in patterns (`kids?`, `child(?:ren)?`).
- Normalize first: lowercase, remove `dr.`/`dr`, collapse whitespace.

## Entity Extraction (runs before intents)
- Doctor: match any doctor-name token of 3+ letters as a whole word (`sharma`, `priya`). If several doctors match, list them and ask which one. If the message names a doctor ("dr xyz") who doesn't exist, say so and list the available doctors.
- Specialty (name, stem or symptom):
  - Cardiology: `heart|chest|bps?|hypertension|ecg|cardiolog\w*`
  - Dermatology: `skin|rash(?:es)?|pimples?|acne|pigmentation|peel|dermatolog\w*`
  - Orthopedics: `bones?|joints?|knees?|back pain|arthritis|fractures?|physio\w*|orthop\w*`
  - Pediatrics: `child(?:ren)?|kids?|babies|baby|newborn|vaccines?|pediatric\w*|paediatric\w*`
  - Neurology: `headaches?|migraines?|nerves?|sleep|stroke|neurolog\w*`
  - General Medicine: `fever|cold|diabetes|thyroid|general (?:medicine|physician)`
- Date: `today`, `tomorrow` or `YYYY-MM-DD`, default `timezone.localdate()`. A past date -> reply that past dates can't be booked. A date-like but invalid string -> ask for YYYY-MM-DD.

## Strict Intent Precedence (Check in Exact Order)
1. **Availability:** `\b(free|available|availability|slots?|open|schedule|when is)\b` (never `hour` or `time` alone).
   - Doctor matched -> that doctor's free slots from `get_available_slots()`; `booking_url="/book/?doctor=<id>"`. If none, say so and suggest tomorrow.
   - Specialty matched, no doctor -> each doctor of that specialty with their free slots.
   - Neither -> every doctor with the count of open slots for the date.
2. **Treatments:** explicit words `\b(treatments?|services?|procedures?|tests?|therapy|therapies|checkups?|prices?)\b`, OR treatment keywords `\b(ecg|peel|acne|vaccination|physio\w*|screening|panel)\b`. Keyword-only matches defer to intent 3 when the message also has `\b(who|doctors?|specialists?)\b`. List treatments (filtered by specialty if matched) with duration and `₹` price.
3. **Doctors & Specialists:** `\b(doctors?|specialists?|who|fees?|cost|working hours)\b` or any specialty keyword. List doctors (filtered by specialty if matched) with specialty, hours (`09:00 – 15:00`) and `₹` fee. A doctor named alone -> show their profile. Set `booking_url` only when exactly one doctor matches.
4. **Greeting:** `\b(hi|hello|hey|namaste|good morning|good afternoon|good evening)\b` ONLY if intents 1-3 did not match.
5. **Fallback:** say what the bot can help with and give 3-4 example questions.

## Endpoint & UI
- `POST /chat/api/ask/` is `@require_POST` and takes JSON `{"message": ...}`. Return 400 JSON for invalid JSON, an empty message, or more than 500 characters.
- In JS, render bot and user text with `textContent` and `white-space: pre-line`, never `innerHTML`.