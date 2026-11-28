# Submission Checklist — Smart Parking Manager

Use this checklist before submitting your MCA Python/Django project to GitHub and your college LMS.

---

## 1. GitHub Project Upload

- [x] `requirements.txt` included with compatible versions (`Django==6.1.3`, `tzdata==2026.6`, etc.).
- [x] `.gitignore` excludes `.venv/`, `__pycache__/`, `*.pyc`, `.env`, secrets, and `db.sqlite3`.
- [x] Migrations (`parking/migrations/0001_initial.py`) and setup command (`setup_demo_data.py`) are included.
- [x] `README.md` includes exact Windows VS Code PowerShell commands, demo credentials, pricing formula, and assumptions.
- [ ] Run `git status` to verify `.venv/` and `db.sqlite3` do **not** appear in tracked/staged files.
- [ ] Create an empty repository on GitHub and push using the commands in `README.md`.
- [ ] Copy the published GitHub repository URL for your LMS submission form.

---

## 2. Screenshots for LMS

All 8 required screenshots have been captured from the live application, saved inside [`screenshots/`](screenshots/), and also merged into a single labeled Word document ([Smart_Parking_Manager_Screenshots.docx](Smart_Parking_Manager_Screenshots.docx)):

- [x] **Login page** -> `screenshots/01_login_page.png`
- [x] **Incorrect-login message and lockout** -> `screenshots/02_incorrect_login_and_lockout.png`
- [x] **Attendant dashboard** -> `screenshots/03_attendant_dashboard.png`
- [x] **Successful vehicle entry** -> `screenshots/04_successful_vehicle_entry.png`
- [x] **Duplicate-vehicle rejection** -> `screenshots/05_duplicate_vehicle_rejection.png`
- [x] **Full-capacity rejection** -> `screenshots/06_full_capacity_rejection.png`
- [x] **Exit receipt showing calculated charges** -> `screenshots/07_exit_receipt_charges.png`
- [x] **Manager read-only dashboard** -> `screenshots/08_manager_readonly_dashboard.png`

---

## 3. Screen Recording for LMS

> **Important**: A screen recording video file has **not** been generated automatically. Follow `DEMO_SCRIPT.md` to record your live walkthrough before uploading to the LMS.

- [ ] Reset demo database if needed (`python manage.py flush --no-input` followed by `python manage.py setup_demo_data`).
- [ ] Start local server (`python manage.py runserver`) in VS Code terminal.
- [ ] Record your browser + terminal walkthrough following the step-by-step sequence in `DEMO_SCRIPT.md` (OBS Studio, Windows Snipping Tool Video, or Xbox Game Bar `Win + Alt + R`).
- [ ] Verify audio/video clarity, including editing `Exit Date & Time (IST)` to demonstrate a long stay (e.g., 2 hours 15 minutes -> Rs. 40).
- [ ] Upload the `.mp4` recording to the LMS.

---

## 4. Presentation for LMS

- [x] Editable 7-slide deck generated at `Smart_Parking_Manager_Presentation.pptx` with speaker notes and real screenshots.
- [ ] Open `Smart_Parking_Manager_Presentation.pptx` in PowerPoint / LibreOffice Impress and replace the placeholders on Slide 1:
  - `[Roll Number]`
  - `[Institution Name]`
  - `[Faculty / Guide Name]`
- [ ] Review all 7 slides and speaker notes so you are ready to present during your viva.
- [ ] Upload `Smart_Parking_Manager_Presentation.pptx` (or exported PDF if required) to the LMS.
