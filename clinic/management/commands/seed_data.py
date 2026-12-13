import os
import logging
from django.core.management.base import BaseCommand
from django.core.management import call_command
from django.conf import settings
from clinic.models import Specialty, Doctor, Treatment

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Seed the database with initial data (idempotent)'

    def handle(self, *args, **options):
        # Create specialties
        specialties_data = [
            {'name': 'Cardiology', 'description': 'Heart and cardiovascular system care'},
            {'name': 'Dermatology', 'description': 'Skin, hair, and nail conditions'},
            {'name': 'Orthopedics', 'description': 'Bones, joints, and musculoskeletal system'},
            {'name': 'Pediatrics', 'description': 'Child health and development'},
            {'name': 'Neurology', 'description': 'Nervous system disorders'},
            {'name': 'General Medicine', 'description': 'Primary care and general health'},
        ]

        for spec_data in specialties_data:
            Specialty.objects.update_or_create(
                name=spec_data['name'],
                defaults={'description': spec_data['description']}
            )

        # Create doctors
        doctors_data = [
            {
                'name': 'Dr. Aarav Sharma',
                'specialty': 'Cardiology',
                'start_hour': 9,
                'end_hour': 15,
                'consultation_fee': 800,
                'photo': 'Doctors/Aarav Sharma.jpg',
                'bio': 'Senior Interventional Cardiologist with 14+ years of experience in preventive heart care, ECG diagnostics, and hypertension management.'
            },
            {
                'name': 'Dr. Priya Nair',
                'specialty': 'Dermatology',
                'start_hour': 10,
                'end_hour': 17,
                'consultation_fee': 600,
                'photo': 'Doctors/Priya Nair.jpg',
                'bio': 'Board-certified Dermatologist specializing in clinical skin care, acne and pigmentation treatments, and laser skin rejuvenation.'
            },
            {
                'name': 'Dr. Rohan Verma',
                'specialty': 'Orthopedics',
                'start_hour': 11,
                'end_hour': 18,
                'consultation_fee': 700,
                'photo': 'Doctors/Rohan Verma.jpg',
                'bio': 'Consultant Orthopedic & Sports Injury Surgeon focusing on joint pain, fracture care, physiotherapy plans, and arthritis management.'
            },
            {
                'name': 'Dr. Ananya Deshmukh',
                'specialty': 'Pediatrics',
                'start_hour': 9,
                'end_hour': 14,
                'consultation_fee': 500,
                'photo': 'Doctors/Ananya Deshmukh.jpg',
                'bio': 'Compassionate Pediatrician with 10+ years of experience in child wellness, immunizations, nutrition counseling, and newborn care.'
            },
            {
                'name': 'Dr. Vikramaditya Rao',
                'specialty': 'Neurology',
                'start_hour': 12,
                'end_hour': 18,
                'consultation_fee': 900,
                'photo': 'Doctors/Vikramaditya Rao.jpg',
                'bio': 'Consultant Neurologist specializing in migraine relief, nerve conduction studies, sleep disorders, and stroke rehabilitation.'
            },
            {
                'name': 'Dr. Meera Kulkarni',
                'specialty': 'General Medicine',
                'start_hour': 9,
                'end_hour': 17,
                'consultation_fee': 400,
                'photo': 'Doctors/Meera Kulkarni.jpg',
                'bio': 'Primary Care Physician handling viral fevers, diabetes management, thyroid disorders, and comprehensive annual health checkups.'
            },
        ]

        for doc_data in doctors_data:
            specialty = Specialty.objects.get(name=doc_data['specialty'])
            doctor, created = Doctor.objects.update_or_create(
                name=doc_data['name'],
                defaults={
                    'specialty': specialty,
                    'start_hour': doc_data['start_hour'],
                    'end_hour': doc_data['end_hour'],
                    'consultation_fee': doc_data['consultation_fee'],
                    'bio': doc_data['bio'],
                }
            )
            # Handle photo - don't overwrite if already set, check if file exists
            if not doctor.photo:
                photo_path = settings.MEDIA_ROOT / doc_data['photo']
                if photo_path.exists():
                    doctor.photo = doc_data['photo']
                    doctor.save()
                else:
                    self.stdout.write(
                        self.style.WARNING(
                            f"Photo not found for {doc_data['name']}: {photo_path}"
                        )
                    )

        # Create treatments
        treatments_data = [
            {'name': '12-Lead ECG & Heart Screening', 'specialty': 'Cardiology', 'duration_minutes': 30, 'price': 1200, 'description': 'Comprehensive cardiac screening with 12-lead ECG'},
            {'name': 'Chemical Peel & Acne Therapy', 'specialty': 'Dermatology', 'duration_minutes': 45, 'price': 2500, 'description': 'Skin rejuvenation and acne treatment'},
            {'name': 'Joint Mobility & Physiotherapy Session', 'specialty': 'Orthopedics', 'duration_minutes': 40, 'price': 1000, 'description': 'Physiotherapy for joint mobility and pain relief'},
            {'name': 'Child Vaccination & Growth Check', 'specialty': 'Pediatrics', 'duration_minutes': 20, 'price': 800, 'description': 'Vaccination and growth monitoring for children'},
            {'name': 'Migraine & Nerve Evaluation', 'specialty': 'Neurology', 'duration_minutes': 45, 'price': 1800, 'description': 'Neurological assessment for migraines and nerve conditions'},
            {'name': 'Full Body Preventive Health Panel', 'specialty': 'General Medicine', 'duration_minutes': 30, 'price': 1500, 'description': 'Comprehensive preventive health screening'},
        ]

        for treat_data in treatments_data:
            specialty = Specialty.objects.get(name=treat_data['specialty'])
            Treatment.objects.update_or_create(
                name=treat_data['name'],
                defaults={
                    'specialty': specialty,
                    'duration_minutes': treat_data['duration_minutes'],
                    'price': treat_data['price'],
                    'description': treat_data['description'],
                }
            )

        self.stdout.write(self.style.SUCCESS('Successfully seeded data'))
