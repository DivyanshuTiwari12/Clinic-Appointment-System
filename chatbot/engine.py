import re
from datetime import date, timedelta

from django.utils import timezone

from appointments.models import Appointment
from appointments.utils import get_slot_remaining_spots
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
BOOKING_RE = re.compile(r"\b(book|booked|bookings?|appointments?|reservations?)\b", re.I)
OWN_BOOKING_RE = re.compile(r"\b(my|our|mine)\b", re.I)
BOOKING_STATUS_RE = re.compile(
    r"\b(done|confirm(?:ed|ation)?|cancel(?:led|ed)?|status|check|find|details?|"
    r"exists?|happening|there)\b",
    re.I,
)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE_RE = re.compile(r"\b\d{10}\b")

NAME_STOPWORDS = (
    r"my|our|mine|me|i|us|we|is|are|was|were|am|be|been|do|does|did|has|have|had|"
    r"the|a|an|any|some|there|this|that|these|those|please|pls|tell|show|find|check|"
    r"get|give|look|up|for|of|on|at|to|with|about|from|and|or|not|no|yes|"
    r"booking|bookings|book|booked|appointment|appointments|reservation|reservations|"
    r"doctor|doctors|dr|done|confirm|confirmed|confirmation|status|cancel|cancelled|"
    r"canceled|details|detail|exists|exist|happening|today|tomorrow|yesterday"
)
NAME_STOPWORD_RE = re.compile(rf"\b(?:{NAME_STOPWORDS})\b", re.I)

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


def _patient_identifier(text, doctors):
    """Return ("name" | "phone" | "email", value) from the message, or (None, None)."""
    phone = PHONE_RE.search(text)
    if phone:
        return "phone", phone.group(0)
    email = EMAIL_RE.search(text)
    if email:
        return "email", email.group(0)

    cleaned = _normalize(text)
    for doctor in doctors:
        for token in _doctor_tokens(doctor):
            cleaned = re.sub(rf"\b{re.escape(token)}\b", " ", cleaned)
    cleaned = NAME_STOPWORD_RE.sub(" ", cleaned)
    cleaned = re.sub(r"[^a-z\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    if len(cleaned) >= 2:
        return "name", cleaned
    return None, None


def _booking_lookup(kind, value):
    bookings = Appointment.objects.select_related(
        "doctor", "doctor__specialty"
    ).order_by("date", "time_slot")

    if kind == "phone":
        return bookings.filter(patient_phone=value)
    if kind == "email":
        return bookings.filter(patient_email__iexact=value)
    return bookings.filter(patient_name__icontains=value)


def _booking_reply(kind, value):
    found = list(_booking_lookup(kind, value))

    if not found:
        label = "that phone number" if kind == "phone" else f'"{value}"'
        return {
            "reply": (
                f"I could not find a booking for {label}. "
                "Please check the spelling, or open the booking page to make a visit."
            ),
            "booking_url": "/book/",
        }

    count = len(found)
    lines = [f"Found {count} booking{'s' if count != 1 else ''}:"]
    for appt in found:
        lines.append(
            f"\u2022 {appt.patient_name} \u2014 {appt.doctor.name} "
            f"({appt.doctor.specialty.name}) \u2014 {_pretty_date(appt.date)} "
            f"at {appt.time_slot} \u2014 {appt.status}"
        )

    if all(appt.status == "Cancelled" for appt in found):
        lines.append("All of these bookings are cancelled. You can book again on /book/.")

    return {"reply": "\n".join(lines), "booking_url": None}


def _slot_label(time, remaining):
    return f"{time} (1 spot left)" if remaining == 1 else f"{time} ({remaining} spots left)"


def _slots_text(remaining_spots):
    return ", ".join(_slot_label(time, count) for time, count in remaining_spots.items())


def _availability_reply(doctor, specialty, date_obj):
    pretty = _pretty_date(date_obj)

    if doctor:
        remaining_spots = get_slot_remaining_spots(doctor, date_obj)
        if remaining_spots:
            return {
                "reply": f"{doctor.name} is free on {pretty} at: {_slots_text(remaining_spots)}.",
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
            remaining_spots = get_slot_remaining_spots(doc, date_obj)
            if remaining_spots:
                any_slots = True
                lines.append(f"\u2022 {doc.name}: {_slots_text(remaining_spots)}")
            else:
                lines.append(f"\u2022 {doc.name}: no free slots")
        if not any_slots:
            lines.append("Everyone is booked on this day. Please try tomorrow.")
        return {"reply": "\n".join(lines), "booking_url": None}

    lines = [f"Open slots on {pretty}:"]
    for doc in Doctor.objects.select_related("specialty").order_by("name"):
        remaining_spots = get_slot_remaining_spots(doc, date_obj)
        spots_total = sum(remaining_spots.values())
        slot_count = len(remaining_spots)
        spot_word = "spot" if spots_total == 1 else "spots"
        slot_word = "slot" if slot_count == 1 else "slots"
        lines.append(
            f"\u2022 {doc.name} \u2014 {spots_total} {spot_word} open "
            f"across {slot_count} {slot_word}"
        )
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

    # 1. Booking status (patient lookup)
    if BOOKING_RE.search(text):
        kind, value = _patient_identifier(text, doctors)
        if kind:
            return _booking_reply(kind, value)
        if OWN_BOOKING_RE.search(text) or BOOKING_STATUS_RE.search(text):
            return {
                "reply": (
                    "Please tell me the full name you used when you booked. "
                    "For example: \"Rahul Mehta booking done?\"\n"
                    "You can also send the 10-digit phone number or the email from the booking."
                ),
                "booking_url": None,
            }

    # 2. Availability
    if AVAILABILITY_RE.search(text):
        return _availability_reply(doctor, specialty, date_obj)

    # 3. Treatments
    keyword_only = TREATMENT_KEYWORD_RE.search(text) and not TREATMENT_EXPLICIT_RE.search(text)
    if TREATMENT_EXPLICIT_RE.search(text) or (keyword_only and not DOCTOR_WORD_RE.search(text)):
        return _treatments_reply(specialty)

    # 4. Doctors & specialists
    if DOCTOR_INTENT_RE.search(text) or specialty:
        return _doctors_reply(doctor, specialty)

    # 5. Greeting
    if GREETING_RE.search(text):
        return {
            "reply": (
                "Hello! I am the clinic assistant. I can show free slots, doctors, fees, treatments "
                "and booking status.\n"
                "Try asking:\n"
                "\u2022 Who is free today?\n"
                "\u2022 What are Dr. Sharma's working hours?\n"
                "\u2022 What is the cost of an ECG?\n"
                "\u2022 Rahul Mehta booking done?"
            ),
            "booking_url": None,
        }

    # 6. Fallback
    return {
        "reply": (
            "I am not sure about that. I can help with:\n"
            "\u2022 Free slots today or tomorrow\n"
            "\u2022 Doctors, specialties and fees\n"
            "\u2022 Treatments and prices\n"
            "\u2022 Check a booking by patient name, phone or email\n"
            'Try asking: "Who is free today?" or "Rahul Mehta booking done?"'
        ),
        "booking_url": None,
    }
