from datetime import datetime, timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from clinic.models import Doctor

from .models import Appointment
from .utils import get_available_slots


class SlotAvailabilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def setUp(self):
        # Dr. Aarav Sharma works 09:00-14:00 (end_hour=15 exclusive).
        self.doctor = Doctor.objects.get(name="Dr. Aarav Sharma")
        self.now = timezone.make_aware(datetime(2026, 3, 2, 8, 0))

    def test_booked_slot_is_removed_from_availability(self):
        booked_date = self.now.date()

        self.assertIn("09:00", get_available_slots(self.doctor, booked_date, now=self.now))

        Appointment.objects.create(
            doctor=self.doctor,
            patient_name="Test Patient",
            patient_email="test@example.com",
            patient_phone="9876543210",
            date=booked_date,
            time_slot="09:00",
        )

        self.assertNotIn("09:00", get_available_slots(self.doctor, booked_date, now=self.now))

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

    def test_double_booking_is_rejected(self):
        self.client.post("/book/", self.valid_payload)
        response = self.client.post("/book/", self.valid_payload)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "That slot was just taken, please pick another.")
        self.assertEqual(Appointment.objects.count(), 1)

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
