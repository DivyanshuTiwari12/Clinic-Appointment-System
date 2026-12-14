import json

from django.core.management import call_command
from django.test import TestCase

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

    def test_invalid_date_asks_for_format(self):
        reply = get_reply("Who is free on 2026-13-40?")["reply"]

        self.assertIn("YYYY-MM-DD", reply)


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
