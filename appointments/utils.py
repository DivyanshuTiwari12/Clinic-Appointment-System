from django.db.models import Count, Q
from django.utils import timezone

from .models import Appointment

MAX_BOOKINGS_PER_SLOT = 4


def _confirmed_counts(doctor, date_obj):
    """Return {"HH:MM": confirmed_count} for one doctor and date."""
    rows = (
        Appointment.objects.filter(
            doctor=doctor, date=date_obj, status="Confirmed"
        )
        .values("time_slot")
        .annotate(count=Count("id"))
    )
    return {row["time_slot"]: row["count"] for row in rows}


def get_slot_remaining_spots(doctor, date_obj, now=None):
    """Return ordered {slot: spots_left} for open, non-elapsed slots.

    Example: {"09:00": 3, "10:00": 4} means 09:00 has 1 confirmed
    booking and 10:00 has none. Slots run from ``start_hour``
    (inclusive) to ``end_hour`` (exclusive). Past dates give an empty
    dict, and today skips hours already started. Only slots with at
    least 1 spot left are included.
    """
    now = timezone.localtime(now) if now is not None else timezone.localtime()

    cleanup_past_appointments(now=now)

    if date_obj < now.date():
        return {}

    slots = [f"{hour:02d}:00" for hour in range(doctor.start_hour, doctor.end_hour)]

    if date_obj == now.date():
        slots = [slot for slot in slots if int(slot[:2]) > now.hour]

    booked_counts = _confirmed_counts(doctor, date_obj)

    remaining = {}
    for slot in slots:
        spots = MAX_BOOKINGS_PER_SLOT - booked_counts.get(slot, 0)
        if spots > 0:
            remaining[slot] = spots
    return remaining


def get_available_slots(doctor, date_obj, now=None):
    """Return the open "HH:MM" slots for a doctor on a given date.

    This is the slot keys of ``get_slot_remaining_spots()``, kept for
    backward compatibility with callers that only need slot times.
    """
    return list(get_slot_remaining_spots(doctor, date_obj, now=now).keys())


def cleanup_past_appointments(now=None):
    """Delete appointments whose slot has passed.

    Removes records with ``date`` before today, and today's records
    whose ``time_slot`` hour (e.g. ``"09:00"``) is earlier than the
    current hour. Returns the number deleted. No status filter:
    a past slot is gone whether it was Confirmed or Cancelled.
    """
    now = timezone.localtime(now) if now is not None else timezone.localtime()

    today_slots = [
        f"{hour:02d}:00" for hour in range(now.hour)
    ]

    expired = Appointment.objects.filter(
        Q(date__lt=now.date())
        | Q(date=now.date(), time_slot__in=today_slots)
    )
    deleted, _ = expired.delete()
    return deleted
