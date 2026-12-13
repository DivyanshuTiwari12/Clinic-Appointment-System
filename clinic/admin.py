from django.contrib import admin
from .models import Specialty, Doctor, Treatment

@admin.register(Specialty)
class SpecialtyAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)

@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ('name', 'specialty', 'start_hour', 'end_hour', 'consultation_fee')
    list_filter = ('specialty',)
    search_fields = ('name',)

@admin.register(Treatment)
class TreatmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'specialty', 'duration_minutes', 'price')
    list_filter = ('specialty',)
    search_fields = ('name',)
