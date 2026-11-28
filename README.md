# Smart Parking Manager

A role-based shopping mall parking management web application built with **Python, Django, SQLite, HTML, CSS, and minimal JavaScript**. Designed for clarity, security, and maintainability as an MCA Python/Django project.

---

## Key Features

- **Role-Based Authentication & Sessions**:
  - Uses Django's built-in authentication, PBKDF2 password hashing, CSRF protection, and server-side sessions.
  - Server-side **3-strike login lockout** (`LoginAttempt` model) blocks a username for **5 minutes** across page refreshes and new sessions after 3 consecutive failed attempts.
  - Failure counter resets automatically upon successful login or after the 5-minute lockout expires.
  - **POST-only logout** ends the session and returns to the login page.
  - Backend view enforcement (`@role_required`) returns `403 Forbidden` if a manager attempts attendant routes or crafts direct POST requests.
- **Parking Slot Management**:
  - 20 default demonstration slots: 10 Car slots (`C01`–`C10`) and 10 Bike slots (`B01`–`B10`).
  - Slot occupancy is derived directly from active `ParkingRecord` entries (`exit_time IS NULL`) so status never goes out of sync.
  - Partial unique database constraints (`unique_active_slot`, `unique_active_vehicle`) and `transaction.atomic()` prevent double-booking.
- **Vehicle Entry (Attendant Only)**:
  - Normalizes vehicle numbers (removes all whitespace and converts to uppercase) so spacing/casing differences cannot bypass duplicate checks.
  - Automatically allocates the lowest free slot matching the selected vehicle type (`Car` or `Bike`).
  - Rejects duplicates, invalid inputs, and full-capacity requests with clear messages.
- **Vehicle Exit & Automatic Billing (Attendant Only)**:
  - Editable `datetime-local` exit timestamp prefilled in **IST (`Asia/Kolkata`)** so testers can verify long stays.
  - Rejects exit times earlier than entry time and blocks repeated exits on the same record.
  - Generates a detailed receipt with entry time, exit time, duration, billable hours, and final charge.
- **Manager Dashboard (Read-Only)**:
  - Displays live total/free/occupied counts, Car and Bike availability, currently parked vehicles, and a read-only overview of all slots with zero entry/exit controls.

---

## Pricing Formula

Both Cars and Bikes use the same tariff:

- **First hour**: Rs. 20
- **Each additional hour (or part hour)**: Rs. 10
- **Maximum charge per stay**: Rs. 100 (per parking stay, not per day)

```python
billable_hours = max(1, math.ceil(duration_in_seconds / 3600))
charge = min(100, 20 + (billable_hours - 1) * 10)
```

| Parking Duration | Billable Hours | Final Charge |
| --- | :---: | :---: |
| 0 minutes | 1 | Rs. 20 |
| 30 minutes | 1 | Rs. 20 |
| 60 minutes (1 hour) | 1 | Rs. 20 |
| 61 minutes | 2 | Rs. 30 |
| 2 hours | 2 | Rs. 30 |
| 2 hours 1 minute | 3 | Rs. 40 |
| 2 hours 15 minutes | 3 | Rs. 40 |
| 8 hours | 8 | Rs. 90 |
| 9 hours | 9 | Rs. 100 |
| 12 hours / 24 hours | 12 / 24 | Rs. 100 (capped) |

---

## Project Structure

```text
Smart Parking Manager/
├── manage.py
├── requirements.txt
├── .gitignore
├── README.md
├── SUBMISSION_CHECKLIST.md
├── DEMO_SCRIPT.md
├── VIVA_PREPARATION.md
├── Smart_Parking_Manager_Presentation.pptx
├── screenshots/
│   ├── 01_login_page.png
│   ├── 02_incorrect_login_and_lockout.png
│   ├── 03_attendant_dashboard.png
│   ├── 04_successful_vehicle_entry.png
│   ├── 05_duplicate_vehicle_rejection.png
│   ├── 06_full_capacity_rejection.png
│   ├── 07_exit_receipt_charges.png
│   └── 08_manager_readonly_dashboard.png
├── smart_parking/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
└── parking/
    ├── __init__.py
    ├── admin.py
    ├── apps.py
    ├── forms.py
    ├── models.py
    ├── pricing.py
    ├── services.py
    ├── tests.py
    ├── urls.py
    ├── views.py
    ├── management/
    │   └── commands/
    │       └── setup_demo_data.py
    ├── migrations/
    │   └── 0001_initial.py
    ├── static/
    │   └── parking/
    │       ├── css/styles.css
    │       └── js/app.js
    └── templates/
        ├── base.html
        ├── 403.html
        └── parking/
            ├── login.html
            ├── attendant_dashboard.html
            └── manager_dashboard.html
```

---

## Setup & Run Instructions (Windows VS Code Terminal)

Open the project folder in VS Code, open a **PowerShell** terminal (`Ctrl + ~`), and run these commands in order:

1. **Create and activate a virtual environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   *(If PowerShell blocks script execution on your machine, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first, then run `.\.venv\Scripts\Activate.ps1`.)*

2. **Install dependencies**:
   ```powershell
   python -m pip install -r requirements.txt
   ```

3. **Apply database migrations**:
   ```powershell
   python manage.py migrate
   ```

4. **Create demo accounts and parking slots (idempotent)**:
   ```powershell
   python manage.py setup_demo_data
   ```

5. **Start the development server**:
   ```powershell
   python manage.py runserver
   ```
   Then open **http://127.0.0.1:8000/** in your browser.

6. **Run the automated test suite**:
   ```powershell
   python manage.py test -v 2
   ```

---

## Demo Login Credentials (Local Demonstration Only)

> **Security Notice**: These credentials are created strictly for **local academic demonstration and testing**. Never use hardcoded demo credentials or `DEBUG = True` in a real production environment.

| Role | Username | Password | Permissions |
| --- | --- | --- | --- |
| **Attendant** | `attendant` | `Attendant@123` | View slots, record vehicle entry, process vehicle exit & billing |
| **Manager** | `manager` | `Manager@123` | View read-only capacity counts, slot overview, and parked vehicles |

---

## Documented Assumptions & Limitations

1. **Lockout Duration (5 Minutes)**: The specification defines blocking after 3 consecutive failed attempts without specifying a duration, so a **5-minute (`300 seconds`)** server-side lockout is used.
2. **Slot Capacity Defaults**: **10 Car slots (`C01`–`C10`)** and **10 Bike slots (`B01`–`B10`)** are seeded as demonstration defaults via `setup_demo_data`. Running the command again does not duplicate slots or overwrite existing data.
3. **Zero-Duration Stay**: If entry time and exit time are identical (`0 seconds`), `billable_hours` defaults to `1`, charging the minimum first-hour tariff of **Rs. 20**.
4. **Vehicle Number Normalization**: Whitespace (leading, trailing, and internal) is removed and characters are uppercased (`MH 12 ab 1234` -> `MH12AB1234`). Only letters, digits, and hyphens (2–20 chars, containing at least one alphanumeric character) are accepted, avoiding overly strict regional plate formats.
5. **Scope Limitations**: Built for a single mall parking facility using SQLite and Django's local development server. Hardware barrier sensors, advance online slot booking, and online payment gateways are intentionally excluded.

---

## GitHub Upload Commands

Before pushing to GitHub, confirm that `.venv/` and `db.sqlite3` are ignored by `.gitignore`:

```powershell
git init
git status
git add .
git commit -m "Build Smart Parking Manager Django application"
git branch -M main
git remote add origin https://github.com/PraweenRawat/Python-Smart-Parking-Manager.git
git push -u origin main
```
