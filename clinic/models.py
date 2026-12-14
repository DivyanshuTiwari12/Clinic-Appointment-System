from django.db import models
from django.core.validators import RegexValidator

class Specialty(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField()

    def __str__(self):
        return self.name

class Doctor(models.Model):
    name = models.CharField(max_length=100, unique=True)
    specialty = models.ForeignKey(Specialty, on_delete=models.CASCADE)
    bio = models.TextField()
    photo = models.ImageField(upload_to="Doctors", blank=True)
    start_hour = models.IntegerField(default=9)
    end_hour = models.IntegerField(default=17)
    consultation_fee = models.DecimalField(max_digits=8, decimal_places=2)

    @property
    def initials(self):
        parts = self.name.split()
        letters = [part[0] for part in parts if part and not part.endswith(".")]
        return "".join(letters[:2]).upper()

    def __str__(self):
        return self.name

class Treatment(models.Model):
    name = models.CharField(max_length=100, unique=True)
    specialty = models.ForeignKey(Specialty, on_delete=models.CASCADE)
    description = models.TextField()
    duration_minutes = models.IntegerField()
    price = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return self.name
