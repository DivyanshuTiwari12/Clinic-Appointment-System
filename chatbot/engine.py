import re
from datetime import date, timedelta

from django.utils import timezone

from appointments.utils import get_available_slots
from clinic.models import Doctor, Specialty, Treatment

AVAILABILITY_RE = re.compile(
    r"\b(free|available|availability|slots?|open|schedule|when is)\b", re.I
)
TREATMENT_EXPLICIT_RE = re.compile(
    r"\b(treatments?|services?|procedures?|tests?|therapy|therapies|checkups?|prices?)\b",
    re.I,
)
TREATMENT_KEYWORD_RE = re.compile(
    r"\b(ecg|peel|acne|vaccination|physio\w*|screening|panel)\b", re.I
)
DOCTOR_WORD_RE = re.compile(r"\b(who|doctors?|specialists?)\b", re.I)
DOCTOR_INTENT_RE = re.compile(
    r"\b(doctors?|specialists?|who|fees?|cost|working hours)\b", re.I
)
GREETING_RE = re.compile(
    r"\b(hi|hello|hey|namaste|good morning|good afternoon|good evening)\b", re.I
)

SPECIALTY_PATTERNS = [
    ("Cardiology", re.compile(r"\b(heart|chest|bps?|hypertension|ecg|cardiolog\w*)\b", re.I)),
    ("Dermatology", re.compile(r"\b(skin|rash(?:es)?|pimples?|acne|pigmentation|peel|dermatolog\w*)\b", re.I)),
    ("Orthopedics", re.compile(r"\b(bones?|joints?|knees?|back pain|arthritis|fractures?|physio\w*|orthop\w*)\b", re.I)),
    ("Pediatrics", re.compile(r"\b(child(?:ren)?|kids?|babies|baby|newborn|vaccines?|pediatric\w*|paediatric\w*)\b", re.I)),
    ("Neurology", re.compile(r"\b(headaches?|migraines?|nerves?|sleep|stroke|neurolog\w*)\b", re.I)),
    ("General Medicine", re.compile(r"\b(fever|cold|diabetes|thyroid|general (?:medicine|physician))\b", re.I)),
]


def _normalize(text):
    text = text.lower().strip()
    text = re.sub(r"\bdr\.?(?=\s|$)", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _money(value):
    return f"\u20b9{int(value):,}"


def _hours(doctor):
    return f"{doctor.start_hour:02d}:00 \u2013 {doctor.end_hour:02d}:00"


def _pretty_date(date_obj):
    return date_obj.strftime("%d %b %Y")


def _doctor_line(doctor):
    return (
        f"{doctor.name} ({doctor.specialty.name}) \u00b7 "
        f"{_hours(doctor)} \u00b7 {_money(doctor.consultation_fee)}"
    )


def _doctor_tokens(doctor):
    short_name = re.sub(r"(?i)^dr\.?\s*", "", doctor.name)
    return {token.lower() for token in re.split(r"\W+", short_name) if len(token) >= 3}


def _match_doctors(text):
    matches = []
    for doctor in Doctor.objects.select_related("specialty").order_by("name"):
        if any(re.search(rf"\b{re.escape(tok)}\b", text) for tok in _doctor_tokens(doctor)):
            matches.append(doctor)
    return matches


def _match_specialty(text):
    for name, pattern in SPECIALTY_PATTERNS:
        if pattern.search(text):
            return Specialty.objects.filter(name__iexact=name).first()
    return None


def _extract_date(text):
    """Return (date_obj, error) where error is None, 'invalid' or 'past'."""
    today = timezone.localdate()

    match = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text)
    if match:
        try:
            date_obj = date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None, "invalid"
        return date_obj, (None if date_obj >= today else "past")

    match = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", text)
    if match:
        try:
            date_obj = date(int(match.group(3)), int(match.group(2)), int(match.group(1)))
        except ValueError:
            return None, "invalid"
        return date_obj, (None if date_obj >= today else "past")

    if re.search(r"\btomorrow\b", text):
        return today + timedelta(days=1), None
    if re.search(r"\btoday\b", text):
        return today, None
    return today, None


def _availability_reply(doctor, specialty, date_obj):
    pretty = _pretty_date(date_obj)

    if doctor:
        slots = get_available_slots(doctor, date_obj)
        if slots:
            return {
                "reply": f"{doctor.name} is free on {pretty} at: {', '.join(slots)}.",
                "booking_url": f"/book/?doctor={doctor.pk}",
            }
        return {
            "reply": (
                f"{doctor.name} has no free slots on {pretty}. "
                "Please try another date or pick another doctor."
            ),
            "booking_url": None,
        }

    if specialty:
        lines = [f"Free slots for {specialty.name} on {pretty}:"]
        any_slots = False
        for doc in Doctor.objects.filter(specialty=specialty).order_by("name"):
            slots = get_available_slots(doc, date_obj)
            if slots:
                any_slots = True
                lines.append(f"\u2022 {doc.name}: {', '.join(slots)}")
            else:
                lines.append(f"\u2022 {doc.name}: no free slots")
        if not any_slots:
            lines.append("Everyone is booked on this day. Please try tomorrow.")
        return {"reply": "\n".join(lines), "booking_url": None}

    lines = [f"Open slots on {pretty}:"]
    for doc in Doctor.objects.select_related("specialty").order_by("name"):
        slots = get_available_slots(doc, date_obj)
        lines.append(f"\u2022 {doc.name} ({doc.specialty.name}): {len(slots)} free")
    lines.append("Name a doctor or specialty to see the times. You can also open /book/ to book.")
    return {"reply": "\n".join(lines), "booking_url": "/book/"}


def _treatments_reply(specialty):
    treatments = Treatment.objects.select_related("specialty").order_by("name")
    if specialty:
        treatments = treatments.filter(specialty=specialty)

    if specialty:
        lines = [f"Treatments in {specialty.name}:"]
    else:
        lines = ["Our treatments:"]

    for treatment in treatments:
        lines.append(
            f"\u2022 {treatment.name} \u2014 {treatment.duration_minutes} min \u2014 "
            f"{_money(treatment.price)}"
        )

    if len(lines) == 1:
        lines.append("No treatments are listed for this specialty yet.")

    lines.append("Tell me a doctor or specialty if you want to book a consultation.")
    return {"reply": "\n".join(lines), "booking_url": None}


def _doctors_reply(doctor, specialty):
    if doctor:
        lines = [
            f"{doctor.name} \u2014 {doctor.specialty.name}",
            f"Hours: {_hours(doctor)}",
            f"Consultation fee: {_money(doctor.consultation_fee)}",
            doctor.bio,
        ]
        return {
            "reply": "\n".join(lines),
            "booking_url": f"/book/?doctor={doctor.pk}",
        }

    doctors = Doctor.objects.select_related("specialty").order_by("name")
    if specialty:
        doctors = doctors.filter(specialty=specialty)
        lines = [f"{specialty.name} doctors:"]
    else:
        lines = ["Our doctors:"]

    doctors = list(doctors)
    for doc in doctors:
        lines.append(f"\u2022 {_doctor_line(doc)}")

    if not doctors:
        lines.append("No doctors are listed for this specialty yet.")

    booking_url = f"/book/?doctor={doctors[0].pk}" if len(doctors) == 1 else None
    return {"reply": "\n".join(lines), "booking_url": booking_url}


def get_reply(message):
    """Return {"reply": str, "booking_url": str | None} for a user message."""
    text = _normalize(message)
    doctors = _match_doctors(text)
    specialty = _match_specialty(text)
    date_obj, date_error = _extract_date(text)

    if date_error == "invalid":
        return {
            "reply": "I did not catch that date. Please write it like YYYY-MM-DD, for example 2026-12-20.",
            "booking_url": None,
        }
    if date_error == "past":
        return {
            "reply": "That date is in the past. Please choose today or a future date.",
            "booking_url": None,
        }

    unknown_doctor = re.search(r"\bdr\.?\s+([a-z]+)", message.lower())
    if unknown_doctor and not doctors:
        lines = ["I could not find that doctor. These doctors are available:"]
        for doc in Doctor.objects.select_related("specialty").order_by("name"):
            lines.append(f"\u2022 {_doctor_line(doc)}")
        return {"reply": "\n".join(lines), "booking_url": None}

    if len(doctors) > 1:
        lines = ["I found more than one doctor. Which one do you mean?"]
        for doc in doctors:
            lines.append(f"\u2022 {_doctor_line(doc)}")
        return {"reply": "\n".join(lines), "booking_url": None}

    doctor = doctors[0] if doctors else None

    # 1. Availability
    if AVAILABILITY_RE.search(text):
        return _availability_reply(doctor, specialty, date_obj)

    # 2. Treatments
    keyword_only = TREATMENT_KEYWORD_RE.search(text) and not TREATMENT_EXPLICIT_RE.search(text)
    if TREATMENT_EXPLICIT_RE.search(text) or (keyword_only and not DOCTOR_WORD_RE.search(text)):
        return _treatments_reply(specialty)

    # 3. Doctors & specialists
    if DOCTOR_INTENT_RE.search(text) or specialty:
        return _doctors_reply(doctor, specialty)

    # 4. Greeting
    if GREETING_RE.search(text):
        return {
            "reply": (
                "Hello! I am the clinic assistant. I can show free slots, doctors, fees and treatments.\n"
                "Try asking:\n"
                "\u2022 Who is free today?\n"
                "\u2022 What are Dr. Sharma's working hours?\n"
                "\u2022 What is the cost of an ECG?"
            ),
            "booking_url": None,
        }

    # 5. Fallback
    return {
        "reply": (
            "I am not sure about that. I can help with:\n"
            "\u2022 Free slots today or tomorrow\n"
            "\u2022 Doctors, specialties and fees\n"
            "\u2022 Treatments and prices\n"
            'Try asking: "Who is free today?" or "What is the cost of an ECG?"'
        ),
        "booking_url": None,
    }
