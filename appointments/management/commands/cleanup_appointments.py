from django.core.management.base import BaseCommand

from appointments.utils import cleanup_past_appointments


class Command(BaseCommand):
    help = "Remove appointments whose date and time slot have passed."

    def handle(self, *args, **options):
        deleted = cleanup_past_appointments()
        self.stdout.write(
            self.style.SUCCESS(
                f"Removed {deleted} expired appointment(s)."
            )
        )
