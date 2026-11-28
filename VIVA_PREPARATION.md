# Viva Preparation Guide — Smart Parking Manager

18 concise, beginner-friendly questions and answers grounded directly in this codebase so you can explain every design decision confidently during your viva.

---

### 1. What is the overall workflow of Smart Parking Manager?
**Answer:**  
A user visits the root URL (`/`), which redirects unauthenticated users to `/login/`. After authenticating via `login_view` (`parking/views.py`), Django creates a session and redirects the user based on their `UserProfile.role`: **Attendants** go to `/attendant/`, and **Managers** go to `/manager/`. The Attendant records vehicle entries (`/entry/` -> allocates the first free matching slot) and vehicle exits (`/exit/` -> calculates parking charges in INR, saves the record, frees the slot, and shows a receipt). The Manager views live counts, currently parked vehicles, and slot statuses in read-only mode.

---

### 2. How are Python functions and modules organized in this project?
**Answer:**  
We split logic into clean single-responsibility modules inside the `parking` app:
- `parking/models.py`: Database tables (`UserProfile`, `LoginAttempt`, `ParkingSlot`, `ParkingRecord`).
- `parking/pricing.py`: Pure billing math (`calculate_parking_charge`, `format_duration`).
- `parking/services.py`: Business logic and atomic transactions (`authenticate_with_lockout`, `normalize_vehicle_number`, `process_vehicle_entry`, `process_vehicle_exit`, `get_dashboard_summary`).
- `parking/forms.py`: Input parsing and validation (`LoginForm`, `VehicleEntryForm`, `VehicleExitForm`).
- `parking/views.py`: HTTP request/response handling and role decorators.
- `parking/urls.py`: URL-to-view routing.

---

### 3. Where are conditional statements (`if/elif/else`) and loops (`for`) used in the project?
**Answer:**  
- **Conditionals**:
  - In `parking/services.py`: checking whether `now < attempt.locked_until`, checking if a vehicle is already parked, checking if `first_free_slot is None`, and rejecting `aware_exit_time < record.entry_time`.
  - In `parking/views.py`: redirecting based on `role == UserProfile.ROLE_ATTENDANT` vs `UserProfile.ROLE_MANAGER`.
  - In Django templates (`attendant_dashboard.html`): `{% if row.is_occupied %}` renders an `Occupied` badge vs a `Free` badge.
- **Loops**:
  - In `setup_demo_data.py`: `for index in range(1, 11)` creates `C01`–`C10` and `B01`–`B10`.
  - In `services.py` (`get_dashboard_summary`): loops over `slots` once to pair each slot with its active record and count total/car/bike availability.
  - In templates: `{% for row in slot_rows %}` renders each row of the parking slots table.

---

### 4. How do Django Models, Views, Templates, Forms, and URLs work together (MVT)?
**Answer:**  
Django follows the **Model–View–Template (MVT)** architecture:
1. **URLs (`parking/urls.py`)** match the browser URL (e.g., `/entry/`) to a view function (`vehicle_entry_view`).
2. **Forms (`parking/forms.py`)** validate and clean submitted POST data (e.g., `VehicleEntryForm.clean_vehicle_number()`).
3. **Views (`parking/views.py`)** check permissions, call `services.py`, and either redirect (Post/Redirect/Get pattern) or pass context data to a template.
4. **Models (`parking/models.py`)** interact with SQLite via Django ORM.
5. **Templates (`parking/templates/parking/*.html`)** render clean HTML using context variables without embedding Python business logic.

---

### 5. Why did we use SQLite and Django's ORM instead of raw SQL queries?
**Answer:**  
SQLite is built into Python, requires zero external database server setup, and stores data persistently in `db.sqlite3`—ideal for a college demonstration. Django's ORM lets us define tables as Python classes, prevents SQL injection automatically through parameterized queries, manages schema changes via migrations (`0001_initial.py`), and enforces constraints cleanly across backends.

---

### 6. What is the difference between Authentication and Authorization in this project?
**Answer:**  
- **Authentication** verifies *who* the user is (username + password checked by Django's `authenticate()` in `authenticate_with_lockout`, plus `login()` starting a session).
- **Authorization** checks *what* an authenticated user is allowed to do. Our custom `@role_required` decorator in `parking/views.py` verifies `get_user_role(request.user)` matches `attendant` or `manager` and raises `PermissionDenied` (HTTP `403`) if unauthorized.

---

### 7. How do Django sessions and POST-only logout work?
**Answer:**  
When `login(request, user)` succeeds, Django stores the user's ID in a server-side session (`django_session` table in SQLite) and sends only a random `sessionid` cookie (`HttpOnly`) to the browser.  
`logout_view` is decorated with `@require_POST` and uses a CSRF-protected `<form method="post">` in `base.html`. Calling `logout(request)` flushes the session data from SQLite and rotates/clears the session cookie. Why POST only? Requiring POST + CSRF prevents malicious links or image tags (`<img src="/logout/">`) from forcibly logging out a user via GET (CSRF logout protection).

---

### 8. How does the 3-attempt login lockout work, and why is it stored on the server?
**Answer:**  
The `LoginAttempt` model stores `username` (lowercased), `failed_attempts`, and `locked_until` in SQLite. Each failed login increments `failed_attempts`; on the 3rd failure, `locked_until` is set to `now + timedelta(minutes=5)`. Because it is stored in SQLite on the server rather than in the browser session or JavaScript, refreshing the page or opening a new browser/incognito window cannot bypass the lockout. When the user logs in successfully or after `locked_until` expires, `failed_attempts` resets to `0`.

---

### 9. How do we prevent a Manager from parking or exiting vehicles via direct URLs or crafted POST requests?
**Answer:**  
We never rely on hiding UI buttons alone. In `parking/views.py`, `attendant_dashboard_view`, `vehicle_entry_view`, and `vehicle_exit_view` are all protected with `@role_required(UserProfile.ROLE_ATTENDANT)`. Even if a logged-in Manager sends a direct GET to `/attendant/` or crafts a POST request to `/entry/` or `/exit/`, the backend raises `PermissionDenied` and returns **HTTP 403 Forbidden** without modifying the database.

---

### 10. How is vehicle number input validated and normalized?
**Answer:**  
`normalize_vehicle_number()` in `parking/services.py` removes all leading, trailing, and internal whitespace (`re.sub(r"\s+", "", raw_value).upper()`) and converts letters to uppercase. For example, `"  mh 12  ab 1234 "` becomes `"MH12AB1234"`. It rejects empty strings, lengths outside 2–20 characters, and symbols outside `A-Z`, `0-9`, and `-`, while remaining flexible enough not to reject valid non-standard or temporary plates.

---

### 11. Why do we store `slot` occupancy by querying `ParkingRecord` instead of keeping an `is_occupied` boolean column on `ParkingSlot`?
**Answer:**  
If `ParkingSlot` had its own `is_occupied` boolean column, a bug or partial failure could mark a slot "Free" while an active `ParkingRecord` still existed (or vice versa), creating conflicting data. By deriving occupancy directly from `ParkingRecord` rows where `exit_time IS NULL`, there is a **single source of truth**.

---

### 12. How are datetimes and timezones handled for `Asia/Kolkata`?
**Answer:**  
In `smart_parking/settings.py`, `TIME_ZONE = 'Asia/Kolkata'` and `USE_TZ = True`. Django stores aware datetimes in UTC in SQLite and converts them to IST (`Asia/Kolkata`) via `ZoneInfo("Asia/Kolkata")` and `timezone.localtime()` when prefilling the `<input type="datetime-local">` field and displaying times. When `VehicleExitForm` parses a naive `datetime-local` value, `to_kolkata_aware()` attaches `ZoneInfo("Asia/Kolkata")` so `(exit_time - entry_time)` always computes exact elapsed time.

---

### 13. Explain `math.ceil` and the pricing formula with a worked example of 2 hours 15 minutes.
**Answer:**  
`calculate_parking_charge(entry_time, exit_time)` in `parking/pricing.py` implements:
```python
duration_in_seconds = (exit_time - entry_time).total_seconds()
billable_hours = max(1, math.ceil(duration_in_seconds / 3600))
charge = min(100, 20 + (billable_hours - 1) * 10)
```
- `math.ceil()` rounds *up* any fractional hour to the next full integer, enforcing "part hours count as full hours."
- `max(1, ...)` ensures even a `0`-second stay counts as `1` billable hour (Rs. 20).
- `min(100, ...)` enforces the Rs. 100 per-stay cap.

**Worked Example — 2 hours 15 minutes:**
1. Convert duration to seconds: `2 * 3600 + 15 * 60 = 7200 + 900 = 8100` seconds.
2. Divide by 3600 seconds/hour: `8100 / 3600 = 2.25` hours.
3. Round up using `math.ceil(2.25)` -> `3`. Take `max(1, 3)` -> **`billable_hours = 3`**.
4. Apply charge formula: `20 + (3 - 1) * 10 = 20 + 20 = 40`.
5. Apply maximum cap: `min(100, 40)` -> **Final Charge = Rs. 40**.

---

### 14. How do database constraints and transactions protect data integrity?
**Answer:**  
`ParkingRecord.Meta.constraints` defines two partial `UniqueConstraint` rules with `condition=Q(exit_time__isnull=True)`:
- `unique_active_slot`: Prevents two active records from using the same `ParkingSlot`.
- `unique_active_vehicle`: Prevents the same normalized `vehicle_number` from having two active records at once.
Both `process_vehicle_entry` and `process_vehicle_exit` run inside `with transaction.atomic():`, and exit uses an atomic conditional update `ParkingRecord.objects.filter(pk=record.pk, exit_time__isnull=True).update(...)` so repeated or simultaneous exit clicks can never charge the same stay twice.

---

### 15. Why did `setup_demo_data` use `get_or_create()` instead of `create()`?
**Answer:**  
`get_or_create()` makes the management command **idempotent**. On the first run, it creates `C01`–`C10`, `B01`–`B10`, `attendant`, and `manager`. If someone runs `python manage.py setup_demo_data` a second time, `get_or_create()` finds the existing rows and skips creating duplicates or overwriting existing user passwords and active parking records.

---

### 16. How does CSRF protection work in this application?
**Answer:**  
Django's `CsrfViewMiddleware` is active in `settings.py`, and every `<form method="post">` (Login, Logout, Vehicle Entry, Vehicle Exit) includes `{% csrf_token %}`. When a POST arrives, Django verifies that the submitted hidden token matches the user's CSRF cookie, blocking cross-site forged POST submissions.

---

### 17. How do you test the application, and what happens when validation fails?
**Answer:**  
`parking/tests.py` uses Django's `TestCase` and `Client` to test 18 scenarios across pricing boundaries, login/lockout/expiry, role permissions (`403`), slot allocation (`C01` before `C02`), whitespace/casing duplicate rejection, full capacity, invalid exit times, repeated exit prevention, dashboard counts, and `setup_demo_data` idempotency. When validation fails (e.g., empty input, duplicate car, or exit earlier than entry), `ValidationError` is caught cleanly in the view and displayed as an inline error banner without crashing or altering the database.

---

### 18. What is the difference between `redirect()` and `render()` in Django views (PRG pattern)?
**Answer:**  
`render()` returns an HTML page directly (HTTP `200`), which we use on GET requests or when re-displaying a form with validation errors. After a *successful* POST (such as vehicle entry or exit), we return `redirect()` (HTTP `302`) following the **Post/Redirect/Get (PRG)** pattern. This prevents the browser from re-submitting the POST form and causing duplicate entries or exit attempts if the user refreshes the page (`F5`).
