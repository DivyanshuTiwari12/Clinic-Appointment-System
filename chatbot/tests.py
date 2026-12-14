import json
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from appointments.models import Appointment
from clinic.models import Doctor

from .engine import get_reply


class ChatbotEngineTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def test_doctor_hours_question_uses_doctor_intent(self):
        reply = get_reply("What are Dr. Sharma's working hours?")["reply"]

        self.assertIn("Dr. Aarav Sharma", reply)
        self.assertIn("09:00", reply)
        self.assertIn("\u20b9800", reply)

    def test_which_doctor_is_best_does_not_trigger_greeting(self):
        reply = get_reply("Which doctor is best?")["reply"]

        self.assertNotIn("Hello", reply)
        self.assertIn("Dr. Priya Nair", reply)

    def test_kidney_stones_does_not_trigger_pediatrics(self):
        reply = get_reply("Do you treat kidney stones?")["reply"]

        self.assertNotIn("Pediatric", reply)
        self.assertNotIn("Pediatrics", reply)
        self.assertIn("I can help with", reply)

    def test_latest_update_does_not_trigger_treatments(self):
        reply = get_reply("What is your latest update?")["reply"]

        self.assertNotIn("12-Lead ECG", reply)
        self.assertNotIn("Our treatments", reply)

    def test_who_is_free_today_uses_availability(self):
        reply = get_reply("Who is free today?")["reply"]

        self.assertIn("Open slots on", reply)
        self.assertIn("Dr. Aarav Sharma", reply)

    def test_ecg_cost_returns_ecg_treatment(self):
        reply = get_reply("What is the cost of an ECG?")["reply"]

        self.assertIn("12-Lead ECG & Heart Screening", reply)
        self.assertIn("\u20b91,200", reply)

    def test_unknown_doctor_gets_helpful_reply(self):
        result = get_reply("When is Dr. Smith available?")

        self.assertIsNone(result["booking_url"])
        self.assertIn("could not find that doctor", result["reply"])
        self.assertIn("Dr. Aarav Sharma", result["reply"])

    def test_availability_for_known_doctor_returns_booking_url(self):
        result = get_reply("Is Dr. Meera free tomorrow?")

        self.assertIn("Dr. Meera Kulkarni", result["reply"])
        self.assertTrue(result["booking_url"].startswith("/book/?doctor="))

    def test_doctor_free_slots_show_remaining_spots(self):
        # Book 1 of 4 spots at 09:00 for tomorrow.
        self.make_booking()
        reply = get_reply("Is Dr. Sharma free tomorrow?")["reply"]

        self.assertIn("09:00 (3 spots left)", reply)
        self.assertIn("10:00 (4 spots left)", reply)

    def test_all_doctors_availability_shows_total_spots(self):
        reply = get_reply("Who is free tomorrow?")["reply"]

        self.assertIn("24 spots open across 6 slots", reply)

    def test_invalid_date_asks_for_format(self):
        reply = get_reply("Who is free on 2026-13-40?")["reply"]

        self.assertIn("YYYY-MM-DD", reply)

    def make_booking(self, **overrides):
        data = {
            "doctor": Doctor.objects.get(name="Dr. Aarav Sharma"),
            "patient_name": "Rahul Mehta",
            "patient_email": "rahul@example.com",
            "patient_phone": "9876543210",
            "date": timezone.localdate() + timedelta(days=1),
            "time_slot": "09:00",
        }
        data.update(overrides)
        return Appointment.objects.create(**data)

    def test_booking_found_by_patient_name(self):
        self.make_booking()
        reply = get_reply("Rahul Mehta booking done?")["reply"]

        self.assertIn("Rahul Mehta", reply)
        self.assertIn("Dr. Aarav Sharma", reply)
        self.assertIn("Confirmed", reply)

    def test_booking_found_by_first_name_only(self):
        self.make_booking()
        reply = get_reply("Did Rahul book any doctor?")["reply"]

        self.assertIn("Found 1 booking", reply)
        self.assertIn("Rahul Mehta", reply)

    def test_booking_found_by_phone(self):
        self.make_booking()
        reply = get_reply("My booking status 9876543210")["reply"]

        self.assertIn("Rahul Mehta", reply)

    def test_cancelled_booking_is_shown_as_cancelled(self):
        self.make_booking(status="Cancelled")
        reply = get_reply("Rahul Mehta booking done?")["reply"]

        self.assertIn("Cancelled", reply)

    def test_unknown_patient_booking_reply(self):
        result = get_reply("Sonia Kapoor booking done?")

        self.assertIn("could not find a booking", result["reply"])
        self.assertEqual(result["booking_url"], "/book/")

    def test_my_booking_without_name_asks_for_name(self):
        reply = get_reply("Is my booking done?")["reply"]

        self.assertIn("full name", reply)


class ChatbotApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def post_message(self, payload):
        return self.client.post(
            "/chat/api/ask/",
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_ask_returns_reply_json(self):
        response = self.post_message({"message": "Who is free today?"})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("reply", body)
        self.assertIn("booking_url", body)

    def test_empty_message_returns_400(self):
        response = self.post_message({"message": ""})

        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_missing_message_returns_400(self):
        response = self.post_message({})

        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_invalid_json_returns_400(self):
        response = self.client.post(
            "/chat/api/ask/", data="not json", content_type="application/json"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_smoke_pages_return_200(self):
        for url in ["/", "/book/", "/chat/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
