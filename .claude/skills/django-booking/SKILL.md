---
name: django-booking
description: Conventions for Django models, media photos, seed data, slot availability, and booking validation in this clinic project.
---
# Django Booking & Data Rules

## Database, Media & Seed Data
- `Doctor.photo` uses `ImageField(upload_to="Doctors", blank=True)` with `MEDIA_URL = '/media/'` and `MEDIA_ROOT = BASE_DIR / 'media'`.
- In `config/urls.py`, when `settings.DEBUG` is `True`, append `static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)`. Ensure `Pillow` is installed and listed in `requirements.txt`.
- In `seed_data`, call `doctor, _ = Doctor.objects.update_or_create(name=..., defaults={...})` WITHOUT `photo` in `defaults`. Afterward, only if `not doctor.photo`: check if `(settings.MEDIA_ROOT / rel_path).exists()`; if so, set `doctor.photo = rel_path` (using forward slashes, e.g., `"Doctors/Aarav Sharma.jpg"`) and call `doctor.save()`, otherwise log a warning and skip without crashing.
- `Appointment.status` uses choices `[("Confirmed", "Confirmed"), ("Cancelled", "Cancelled")]`, default `"Confirmed"`.
- Enforce double-booking prevention at the DB level using `UniqueConstraint(fields=["doctor", "date", "time_slot"], condition=Q(status="Confirmed"), name="unique_confirmed_slot")`.
- Validate `patient_phone` with a `RegexValidator` requiring exactly 10 digits.

## Slot Availability (`appointments/utils.py`)
- `get_available_slots(doctor, date_obj, now=None)`:
  1. Normalize `now`: `now = timezone.localtime(now) if now is not None else timezone.localtime()`. (`now` must be timezone-aware; tests must construct it with `timezone.make_aware(datetime(...))`).
  2. Return `[]` immediately if `date_obj < now.date()`.
  3. Build hourly strings formatted explicitly as `f"{hour:02d}:00"` (so `"09:00"`, never `"9:00"`) for `range(doctor.start_hour, doctor.end_hour)`.
  4. Exclude slots with `status="Confirmed"` appointments for that doctor and date.
  5. If `date_obj == now.date()`, exclude any slot where `hour <= now.hour`.

## Booking `POST` Validation & Transaction Safety
1. Validate `date` first: if `date_obj < timezone.localdate()`, reject immediately and display `"Please choose today or a future date."`
2. Check that the requested `time_slot` is in `get_available_slots(doctor, date_obj)`; if not, display `"That slot was just taken, please pick another."`
3. Save inside its own atomic block wrapped in `try/except IntegrityError` so failed inserts roll back cleanly inside Django's `TestCase` transaction:
   ```python
   try:
       with transaction.atomic():
           Appointment.objects.create(...)
   except IntegrityError:
       # show "That slot was just taken, please pick another."
   ```
