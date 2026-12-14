from django.shortcuts import render

from .models import Doctor, Specialty, Treatment


def home(request):
    doctors = Doctor.objects.select_related("specialty").order_by("name")
    specialties = Specialty.objects.all()
    treatments = Treatment.objects.select_related("specialty").order_by("specialty__name", "name")
    context = {
        "doctors": doctors,
        "specialties": specialties,
        "treatments": treatments,
    }
    return render(request, "clinic/home.html", context)
