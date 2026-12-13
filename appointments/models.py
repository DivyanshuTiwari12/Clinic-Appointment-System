from django.db import models
from django.db.models import Q
from django.core.validators import RegexValidator
from clinic.models import Doctor

class Appointment(models.Model):
    STATUS_CHOICES = [
        ('Confirmed', 'Confirmed'),
        ('Cancelled', 'Cancelled'),
    ]

    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE)
    patient_name = models.CharField(max_length=100)
    patient_email = models.EmailField()
    patient_phone = models.CharField(
        max_length=10,
        validators=[RegexValidator(r'^\d{10}$', 'Phone number must be 10 digits')]
    )
    date = models.DateField()
    time_slot = models.CharField(max_length=5)  # e.g., "09:00"
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='Confirmed')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['doctor', 'date', 'time_slot'],
                condition=Q(status='Confirmed'),
                name='unique_confirmed_slot'
            )
        ]

    def __str__(self):
        return f"{self.patient_name} - Dr. {self.doctor.name} on {self.date} at {self.time_slot}"
