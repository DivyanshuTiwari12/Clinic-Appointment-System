from django.core.management import call_command
from django.test import TestCase


class HomePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def test_home_page_shows_seeded_doctors_and_treatments(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)

        # Doctors
        self.assertContains(response, "Dr. Aarav Sharma")
        self.assertContains(response, "Dr. Meera Kulkarni")
        self.assertContains(response, "Cardiology")
        self.assertContains(response, "General Medicine")

        # Treatments
        self.assertContains(response, "12-Lead ECG &amp; Heart Screening")
        self.assertContains(response, "Full Body Preventive Health Panel")

        # Booking links and INR fees
        self.assertContains(response, "/book/?doctor=")
        self.assertContains(response, "&#8377;")
