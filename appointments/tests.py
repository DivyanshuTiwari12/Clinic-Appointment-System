from datetime import datetime, timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from clinic.models import Doctor

from .models import Appointment
from .utils import MAX_BOOKINGS_PER_SLOT, cleanup_past_appointments, get_available_slots, get_slot_remaining_spots


class SlotAvailabilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def setUp(self):
        # Dr. Aarav Sharma works 09:00-14:00 (end_hour=15 exclusive).
        self.doctor = Doctor.objects.get(name="Dr. Aarav Sharma")
        self.now = timezone.make_aware(datetime(2026, 3, 2, 8, 0))

    def test_slot_fills_after_four_confirmed_bookings(self):
        booked_date = self.now.date()

        self.assertIn("09:00", get_available_slots(self.doctor, booked_date, now=self.now))
        self.assertEqual(
            get_slot_remaining_spots(self.doctor, booked_date, now=self.now)["09:00"], 4
        )

        for i in range(1, 4):
            Appointment.objects.create(
                doctor=self.doctor,
                patient_name=f"Test Patient {i}",
                patient_email=f"test{i}@example.com",
                patient_phone="9876543210",
                date=booked_date,
                time_slot="09:00",
            )
            self.assertIn(
                "09:00",
                get_available_slots(self.doctor, booked_date, now=self.now),
            )
            self.assertEqual(
                get_slot_remaining_spots(self.doctor, booked_date, now=self.now)["09:00"],
                MAX_BOOKINGS_PER_SLOT - i,
            )

        Appointment.objects.create(
            doctor=self.doctor,
            patient_name="Test Patient 4",
            patient_email="test4@example.com",
            patient_phone="9876543210",
            date=booked_date,
            time_slot="09:00",
        )

        self.assertNotIn(
            "09:00", get_available_slots(self.doctor, booked_date, now=self.now)
        )
        self.assertNotIn(
            "09:00",
            get_slot_remaining_spots(self.doctor, booked_date, now=self.now),
        )

    def test_cancelled_appointment_keeps_slot_free(self):
        booked_date = self.now.date()

        Appointment.objects.create(
            doctor=self.doctor,
            patient_name="Test Patient",
            patient_email="test@example.com",
            patient_phone="9876543210",
            date=booked_date,
            time_slot="09:00",
            status="Cancelled",
        )

        self.assertIn("09:00", get_available_slots(self.doctor, booked_date, now=self.now))

    def test_past_date_has_no_slots(self):
        past_date = self.now.date() - timedelta(days=1)
        self.assertEqual(get_available_slots(self.doctor, past_date, now=self.now), [])

    def test_todays_elapsed_hours_are_excluded(self):
        now = timezone.make_aware(datetime(2026, 3, 2, 11, 30))
        slots = get_available_slots(self.doctor, now.date(), now=now)

        self.assertNotIn("09:00", slots)
        self.assertNotIn("10:00", slots)
        self.assertNotIn("11:00", slots)
        self.assertIn("12:00", slots)

    def test_slot_format_is_zero_padded(self):
        slots = get_available_slots(self.doctor, self.now.date() + timedelta(days=1), now=self.now)
        self.assertEqual(slots, ["09:00", "10:00", "11:00", "12:00", "13:00", "14:00"])



class CleanupPastAppointmentsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def setUp(self):
        self.doctor = Doctor.objects.get(name="Dr. Aarav Sharma")
        # Fixed now: Monday 2026-03-02 10:00 local time.
        self.now = timezone.make_aware(datetime(2026, 3, 2, 10, 0))
        self.today = self.now.date()

    def make(self, date_obj, time_slot, **kw):
        data = dict(
            doctor=self.doctor,
            patient_name="Test Patient",
            patient_email="test@example.com",
            patient_phone="9876543210",
            date=date_obj,
            time_slot=time_slot,
        )
        data.update(kw)
        return Appointment.objects.create(**data)

    def test_past_date_appointment_deleted(self):
        self.make(self.today - timedelta(days=1), "09:00")
        deleted = cleanup_past_appointments(now=self.now)
        self.assertEqual(deleted, 1)
        self.assertEqual(Appointment.objects.count(), 0)

    def test_earlier_today_appointment_deleted(self):
        self.make(self.today, "09:00")
        deleted = cleanup_past_appointments(now=self.now)
        self.assertEqual(deleted, 1)
        self.assertEqual(Appointment.objects.count(), 0)

    def test_current_hour_appointment_kept(self):
        # Slot hour equal to now.hour is not < now.hour, so it stays.
        self.make(self.today, "10:00")
        self.assertEqual(cleanup_past_appointments(now=self.now), 0)
        self.assertEqual(Appointment.objects.count(), 1)

    def test_future_today_and_future_date_kept(self):
        self.make(self.today, "12:00")
        self.make(self.today + timedelta(days=1), "09:00")
        self.assertEqual(cleanup_past_appointments(now=self.now), 0)
        self.assertEqual(Appointment.objects.count(), 2)

    def test_cleanup_removes_only_expired(self):
        self.make(self.today - timedelta(days=2), "09:00")
        self.make(self.today, "09:00")
        self.make(self.today, "14:00")
        self.make(self.today + timedelta(days=1), "09:00")
        deleted = cleanup_past_appointments(now=self.now)
        self.assertEqual(deleted, 2)
        remaining = set(
            Appointment.objects.values_list("date", "time_slot")
        )
        self.assertEqual(
            remaining,
            {
                (self.today, "14:00"),
                (self.today + timedelta(days=1), "09:00"),
            },
        )

    def test_get_available_slots_triggers_cleanup(self):
        expired = self.make(self.today, "09:00")
        get_available_slots(
            self.doctor, self.today + timedelta(days=1), now=self.now
        )
        self.assertFalse(Appointment.objects.filter(pk=expired.pk).exists())

    def test_cancelled_past_appointment_also_deleted(self):
        self.make(self.today - timedelta(days=1), "09:00", status="Cancelled")
        self.assertEqual(cleanup_past_appointments(now=self.now), 1)

    def test_command_removes_expired(self):
        from io import StringIO

        self.make(timezone.localdate() - timedelta(days=1), "09:00")
        self.make(timezone.localdate() + timedelta(days=1), "09:00")
        out = StringIO()
        call_command("cleanup_appointments", stdout=out)
        self.assertIn("Removed 1 expired", out.getvalue())
        self.assertEqual(Appointment.objects.count(), 1)


class BookingViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def setUp(self):
        self.doctor = Doctor.objects.get(name="Dr. Aarav Sharma")
        self.booking_date = timezone.localdate() + timedelta(days=1)
        self.valid_payload = {
            "doctor": str(self.doctor.pk),
            "date": self.booking_date.isoformat(),
            "time_slot": "09:00",
            "patient_name": "Test Patient",
            "patient_email": "test@example.com",
            "patient_phone": "9876543210",
        }

    def test_booking_creates_confirmation(self):
        response = self.client.post("/book/", self.valid_payload)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Appointment confirmed")
        self.assertEqual(Appointment.objects.count(), 1)

    def test_four_patients_fit_and_fifth_is_rejected(self):
        # Bookings 1-4 in the same slot succeed.
        for i in range(1, 5):
            payload = dict(
                self.valid_payload,
                patient_name=f"Test Patient {i}",
                patient_email=f"test{i}@example.com",
            )
            response = self.client.post("/book/", payload)
            self.assertContains(response, "Appointment confirmed")
        self.assertEqual(Appointment.objects.count(), 4)

        # The 5th booking in that slot is rejected cleanly.
        payload = dict(
            self.valid_payload,
            patient_name="Test Patient 5",
            patient_email="test5@example.com",
        )
        response = self.client.post("/book/", payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "That slot is now full (max 4 patients), please pick another.",
        )
        self.assertEqual(Appointment.objects.count(), 4)

    def test_past_date_post_is_rejected(self):
        past = timezone.localdate() - timedelta(days=1)
        payload = dict(self.valid_payload, date=past.isoformat())

        response = self.client.post("/book/", payload)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please choose today or a future date.")
        self.assertEqual(Appointment.objects.count(), 0)

    def test_slot_outside_doctor_hours_is_rejected(self):
        payload = dict(self.valid_payload, time_slot="16:00")

        response = self.client.post("/book/", payload)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "That slot was just taken, please pick another.")
        self.assertEqual(Appointment.objects.count(), 0)

    def test_invalid_phone_is_rejected(self):
        payload = dict(self.valid_payload, patient_phone="12345")

        response = self.client.post("/book/", payload)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Phone number must be 10 digits.")
        self.assertEqual(Appointment.objects.count(), 0)

    def test_book_page_prefills_doctor(self):
        response = self.client.get(f"/book/?doctor={self.doctor.pk}")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Book an Appointment")
        self.assertContains(response, f'value="{self.doctor.pk}"')


class SlotsApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def setUp(self):
        self.doctor = Doctor.objects.get(name="Dr. Aarav Sharma")
        self.future_date = timezone.localdate() + timedelta(days=1)

    def test_valid_request_returns_slots(self):
        response = self.client.get(
            f"/book/api/slots/?doctor_id={self.doctor.pk}&date={self.future_date.isoformat()}"
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["slots"][0], "09:00")

    def test_valid_request_returns_remaining_spots(self):
        # Book 1 of 4 spots at 09:00 and 3 of 4 spots at 10:00.
        for i in range(1):
            Appointment.objects.create(
                doctor=self.doctor,
                patient_name=f"Test Patient {i}",
                patient_email=f"api{i}@example.com",
                patient_phone="9876543210",
                date=self.future_date,
                time_slot="09:00",
            )
        for i in range(1, 4):
            Appointment.objects.create(
                doctor=self.doctor,
                patient_name=f"Test Patient {i}",
                patient_email=f"api{i}@example.com",
                patient_phone="9876543210",
                date=self.future_date,
                time_slot="10:00",
            )

        response = self.client.get(
            f"/book/api/slots/?doctor_id={self.doctor.pk}&date={self.future_date.isoformat()}"
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["slots"], ["09:00", "10:00", "11:00", "12:00", "13:00", "14:00"])
        details = {d["time"]: d for d in payload["slot_details"]}
        self.assertEqual(details["09:00"]["remaining"], 3)
        self.assertEqual(details["09:00"]["label"], "09:00 (3 spots left)")
        self.assertEqual(details["10:00"]["remaining"], 1)
        self.assertEqual(details["10:00"]["label"], "10:00 (1 spot left)")
        self.assertEqual(details["11:00"]["remaining"], 4)
        self.assertEqual(details["11:00"]["label"], "11:00 (4 spots left)")

    def test_missing_doctor_id_returns_400(self):
        response = self.client.get(f"/book/api/slots/?date={self.future_date.isoformat()}")

        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_missing_date_returns_400(self):
        response = self.client.get(f"/book/api/slots/?doctor_id={self.doctor.pk}")

        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_invalid_doctor_id_returns_400(self):
        response = self.client.get(
            "/book/api/slots/?doctor_id=abc&date=2026-03-02"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_unknown_doctor_returns_400(self):
        response = self.client.get(
            "/book/api/slots/?doctor_id=999999&date=2026-03-02"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_invalid_date_returns_400(self):
        response = self.client.get(
            f"/book/api/slots/?doctor_id={self.doctor.pk}&date=2026-13-40"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())
