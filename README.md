<div align="center">

# 🩺 MediCare Clinic

**A doctor appointment booking site with a rule-based chat assistant.**
No external AI services. Every answer comes from the database.

[![Django](https://img.shields.io/badge/Django-5.2-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Tests](https://img.shields.io/badge/tests-32%20passing-2ea44f?style=for-the-badge&logo=checkmarx&logoColor=white)](#-tests)

</div>

---

## ✨ What it does

| Page | Path | What you get |
| :--- | :--- | :--- |
| 🏠 **Home** | `/` | Hero section, specialty filter, doctor cards, treatment list |
| 📅 **Booking** | `/book/` | Pick a doctor and date, see live free slots, confirm a visit |
| 💬 **Chat** | `/chat/` | Ask about doctors, fees, hours, slots and prices |
| 🛠️ **Admin** | `/admin/` | Full CRUD for doctors, treatments and appointments |

### Highlights

- 🎯 **Live slot list.** Slots load from an API and update when you change the doctor or the date.
- 🔒 **No double booking.** A database constraint blocks two confirmed visits for the same doctor, date and time.
- ⏰ **Past times are hidden.** Today's slots that already started do not show.
- 🤖 **Local chatbot.** Regex intents plus database queries — no API key, no cost, no data leaves the machine.
- 🪙 **Fees in rupees.** Shown as `₹1,200` in the Indian number format.
- 🖼️ **Photo fallback.** A doctor with no photo shows their initials.

---

## 🧰 Tech stack

- **Django 5.2** — models, views, templates, admin
- **SQLite** — the database file is `db.sqlite3`
- **Vanilla JavaScript** — slot fetching and the chat widget, no framework
- **Pillow** — doctor photo uploads
- **Hand-written CSS** — one stylesheet, no external UI kit

---

## 🚀 Quick start

```bash
# 1. Create and activate a virtual environment
python -m venv env
source env/Scripts/activate        # Windows (Git Bash)

# 2. Install the packages
pip install -r requirements.txt

# 3. Build the database and load the demo data
python manage.py migrate
python manage.py seed_data

# 4. Run the site
python manage.py runserver
```

Open **<http://127.0.0.1:8000/>**.

The `seed_data` command is safe to run again — it updates rows instead of adding duplicates.

---

## 🗂️ Project layout

```text
clinic-booking/
├── config/                 # settings, root URLs
├── clinic/                 # Specialty, Doctor, Treatment + home page
│   └── management/commands/seed_data.py
├── appointments/           # Appointment model, booking page, slot logic
│   └── utils.py            # ← the only place slot rules live
├── chatbot/                # chat page and rule engine
│   └── engine.py           # ← get_reply(message)
├── templates/              # base.html + one folder per app
├── static/css/style.css    # all site styles
├── media/Doctors/          # uploaded photos
└── manage.py
```

### Data model

```text
Specialty ──< Doctor ──< Appointment
    └──────< Treatment
```

| Model | Key fields |
| :--- | :--- |
| `Specialty` | `name`, `description` |
| `Doctor` | `name`, `specialty`, `bio`, `photo`, `start_hour`, `end_hour`, `consultation_fee` |
| `Treatment` | `name`, `specialty`, `description`, `duration_minutes`, `price` |
| `Appointment` | `doctor`, `patient_name`, `patient_email`, `patient_phone`, `date`, `time_slot`, `status` |

`start_hour` is inclusive and `end_hour` is exclusive. `09` to `15` gives slots 09:00 through 14:00.

---

## 🌱 Demo data

Six specialties, six doctors and six treatments:

| Doctor | Specialty | Hours | Fee |
| :--- | :--- | :--- | ---: |
| Dr. Aarav Sharma | Cardiology | 09:00 – 15:00 | ₹800 |
| Dr. Priya Nair | Dermatology | 10:00 – 17:00 | ₹600 |
| Dr. Rohan Verma | Orthopedics | 11:00 – 18:00 | ₹700 |
| Dr. Ananya Deshmukh | Pediatrics | 09:00 – 14:00 | ₹500 |
| Dr. Vikramaditya Rao | Neurology | 12:00 – 18:00 | ₹900 |
| Dr. Meera Kulkarni | General Medicine | 09:00 – 17:00 | ₹400 |

Treatments include **12-Lead ECG & Heart Screening** (₹1,200), **Migraine & Nerve Evaluation** (₹1,800) and **Full Body Preventive Health Panel** (₹1,500).

---

## 💬 Chat examples

Try these on `/chat/`:

```text
Who is free today?
Who is free tomorrow?
What are Dr. Sharma's working hours?
Show me cardiologists
What is the cost of an ECG?
Which treatments do you offer?
Rahul Mehta booking done?
Is my booking confirmed?
Hi
```

You can also check a booking by the 10-digit phone number or the email used at booking.

The engine checks intents in this order: **booking status → availability → treatments → doctors → greeting → fallback**. A doctor name you do not have returns the list of real doctors. The reply can include a **Book Now** button that pre-selects the doctor.

---

## 📅 Booking rules

- The date must be today or later.
- Only future slots are offered for today.
- One confirmed appointment per doctor, date and time.
- The phone number must be exactly 10 digits.
- On success you get a confirmation card with your details.

---

## ✅ Tests

```bash
python manage.py test
```

`Ran 32 tests ... OK`

The suite covers slot generation, double booking, past dates, elapsed hours, API errors, phone validation, pre-selection and each chatbot intent.

---

## 🧹 Managing data

Everything lives in `db.sqlite3`. It holds the seeded catalog and all bookings. Chat messages are **not** stored.

**Delete all appointments** (doctors and treatments stay):

```bash
python manage.py shell -c "from appointments.models import Appointment; print(Appointment.objects.all().delete())"
```

**Reset the whole database:**

```bash
rm db.sqlite3
python manage.py migrate
python manage.py seed_data
```

> ⚠️ A reset removes every booking, including cancelled ones.

---

## 📝 Notes

- `TIME_ZONE` is `Asia/Kolkata`, so all slots and "today" use Indian time.
- Chat text is inserted with `textContent`, never `innerHTML`.
- `env/` and `db.sqlite3` are ignored by git. The doctor photos in `media/` are part of the repo.

<div align="center">

**Built with Django and no external AI.** 🩺

</div>
