from django.contrib import admin
from .models import Appointment

@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('patient_name', 'doctor', 'date', 'time_slot', 'status')
    list_filter = ('status', 'doctor', 'date')
    search_fields = ('patient_name', 'patient_email', 'patient_phone')
