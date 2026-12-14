from django.utils import timezone

from .models import Appointment


def get_available_slots(doctor, date_obj, now=None):
    """Return the free ""HH:MM"" slots for a doctor on a given date.

    Slots run from ``start_hour`` (inclusive) to ``end_hour`` (exclusive).
    Past dates give an empty list. Today skips hours already started.
    """
    now = timezone.localtime(now) if now is not None else timezone.localtime()

    if date_obj < now.date():
        return []

    slots = [f"{hour:02d}:00" for hour in range(doctor.start_hour, doctor.end_hour)]

    booked = set(
        Appointment.objects.filter(
            doctor=doctor, date=date_obj, status="Confirmed"
        ).values_list("time_slot", flat=True)
    )
    slots = [slot for slot in slots if slot not in booked]

    if date_obj == now.date():
        slots = [slot for slot in slots if int(slot[:2]) > now.hour]

    return slots
