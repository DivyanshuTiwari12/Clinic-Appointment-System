import re
from datetime import datetime

from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone

from clinic.models import Doctor

from .models import Appointment
from .utils import MAX_BOOKINGS_PER_SLOT, cleanup_past_appointments, get_available_slots, get_slot_remaining_spots

PHONE_PATTERN = re.compile(r"^\d{10}$")


def book(request):
    cleanup_past_appointments()
    doctors = Doctor.objects.select_related("specialty").order_by("name")
    today = timezone.localdate()

    if request.method == "POST":
        data = request.POST
        doctor = None
        date_obj = None
        errors = {}

        doctor_id = data.get("doctor", "").strip()
        if doctor_id.isdigit():
            doctor = Doctor.objects.filter(pk=int(doctor_id)).first()
        if doctor is None:
            errors["doctor"] = "Please select a doctor."

        date_str = data.get("date", "").strip()
        try:
            date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            errors["date"] = "Please choose a valid date."
        else:
            if date_obj < today:
                errors["date"] = "Please choose today or a future date."

        patient_name = data.get("patient_name", "").strip()
        if not patient_name:
            errors["patient_name"] = "Please enter your name."

        patient_email = data.get("patient_email", "").strip()
        if not patient_email or "@" not in patient_email:
            errors["patient_email"] = "Please enter a valid email address."

        patient_phone = data.get("patient_phone", "").strip()
        if not PHONE_PATTERN.match(patient_phone):
            errors["patient_phone"] = "Phone number must be 10 digits."

        time_slot = data.get("time_slot", "").strip()

        if not errors:
            available = get_available_slots(doctor, date_obj)
            if time_slot not in available:
                confirmed_count = Appointment.objects.filter(
                    doctor=doctor,
                    date=date_obj,
                    time_slot=time_slot,
                    status="Confirmed",
                ).count()
                if confirmed_count >= MAX_BOOKINGS_PER_SLOT:
                    errors["time_slot"] = (
                        "That slot is now full (max 4 patients), "
                        "please pick another."
                    )
                else:
                    errors["time_slot"] = "That slot was just taken, please pick another."

        if not errors:
            try:
                with transaction.atomic():
                    # Lock the doctor row so two requests cannot both
                    # pass the count check at the same time.
                    locked_doctor = Doctor.objects.select_for_update().get(
                        pk=doctor.pk
                    )
                    confirmed_count = Appointment.objects.filter(
                        doctor=locked_doctor,
                        date=date_obj,
                        time_slot=time_slot,
                        status="Confirmed",
                    ).count()
                    if confirmed_count >= MAX_BOOKINGS_PER_SLOT:
                        errors["time_slot"] = (
                            "That slot is now full (max 4 patients), "
                            "please pick another."
                        )
                    else:
                        appointment = Appointment.objects.create(
                            doctor=locked_doctor,
                            patient_name=patient_name,
                            patient_email=patient_email,
                            patient_phone=patient_phone,
                            date=date_obj,
                            time_slot=time_slot,
                        )
            except IntegrityError:
                errors["time_slot"] = "That slot was just taken, please pick another."
            else:
                if not errors:
                    return render(
                        request,
                        "appointments/book.html",
                        {"doctors": doctors, "today": today, "appointment": appointment},
                    )

        context = {
            "doctors": doctors,
            "today": today,
            "errors": errors,
            "selected_doctor": doctor,
            "form_data": {
                "doctor": doctor_id,
                "date": date_str,
                "patient_name": patient_name,
                "patient_email": patient_email,
                "patient_phone": patient_phone,
                "time_slot": time_slot,
            },
        }
        return render(request, "appointments/book.html", context)

    # GET
    selected_doctor = None
    doctor_id = request.GET.get("doctor", "").strip()
    if doctor_id.isdigit():
        selected_doctor = Doctor.objects.filter(pk=int(doctor_id)).first()

    context = {
        "doctors": doctors,
        "today": today,
        "selected_doctor": selected_doctor,
        "form_data": {
            "doctor": str(selected_doctor.pk) if selected_doctor else "",
            "date": today.isoformat(),
        },
    }
    return render(request, "appointments/book.html", context)


def slots_api(request):
    doctor_id = request.GET.get("doctor_id", "").strip()
    date_str = request.GET.get("date", "").strip()

    if not doctor_id or not date_str:
        return JsonResponse(
            {"error": "doctor_id and date are required."}, status=400
        )

    if not doctor_id.isdigit():
        return JsonResponse({"error": "Invalid doctor_id."}, status=400)

    doctor = Doctor.objects.filter(pk=int(doctor_id)).first()
    if doctor is None:
        return JsonResponse({"error": "Doctor not found."}, status=400)

    try:
        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return JsonResponse({"error": "Invalid date. Use YYYY-MM-DD."}, status=400)

    remaining_spots = get_slot_remaining_spots(doctor, date_obj)
    slot_details = [
        {
            "time": time,
            "remaining": remaining,
            "label": (
                f"{time} (1 spot left)"
                if remaining == 1
                else f"{time} ({remaining} spots left)"
            ),
        }
        for time, remaining in remaining_spots.items()
    ]

    return JsonResponse({"slots": list(remaining_spots.keys()), "slot_details": slot_details})
