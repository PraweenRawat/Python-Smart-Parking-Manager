# Demo Screen-Recording Script (~3.5 Minutes)

Follow this practical sequence while recording your screen to demonstrate every requirement clearly.

---

## Preparation (Before Starting Recording)

1. Open VS Code in `D:\Smart Parking Manager` and activate the virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. Reset to a clean demo state (optional if you tested earlier):
   ```powershell
   python manage.py flush --no-input
   python manage.py setup_demo_data
   ```
3. Run tests once on camera or keep ready, then start the server:
   ```powershell
   python manage.py runserver
   ```
4. Open `http://127.0.0.1:8000/` in your browser (it automatically redirects to `/login/`).

---

## Step-by-Step Recording Sequence

### Step 1: Protected Routes & Login Lockout (~40 sec)
- Point out that visiting `http://127.0.0.1:8000/attendant/` directly while logged out redirects back to `/login/`.
- Enter username `manager` with a wrong password **3 times** (`wrong1`, `wrong2`, `wrong3`).
  - Show the remaining-attempts warnings (`2 attempts remaining`, `1 attempt remaining`).
  - After the 3rd failure, show the **5-minute server-side lockout** message.
- Refresh the page (`F5`) and try entering the *correct* password `Manager@123` to prove the block persists on the server and cannot be bypassed.
- *(Tip for recording: in a second terminal tab, run the quick reset below or wait if recording separately, OR test lockout on a dummy username like `demo_test` so `manager` stays unlocked for Step 7!)*
  - **Pro Tip**: Test the 3 wrong logins on username `demo_test` instead of `manager` during recording so `manager` works immediately in Step 7!

### Step 2: Attendant Login & Initial Dashboard (~25 sec)
- Sign in as `attendant` / `Attendant@123`.
- Point out the header showing username `attendant`, role badge `ATTENDANT`, and `Logout` button.
- Show the 5 summary cards: **Total 20**, **Free 20**, **Occupied 0**, **Car Slots 10 / 10**, **Bike Slots 10 / 10**, and the ordered slots table (`C01`–`C10`, `B01`–`B10`).

### Step 3: Vehicle Entry & Normalization (~30 sec)
- Enter `  mh 12  ab 1234 ` (mixed case and extra spaces) and select `Car`, then click **Park Vehicle & Assign Slot**.
- Show the confirmation banner: `MH12AB1234 (Car) assigned to slot C01` with IST entry time.
- Park one Bike (`DL05BK2026`, `Bike`) and show it automatically receives `B01`.
- Point out updated counts: **Free 18**, **Occupied 2**, **Car 9 / 10**, **Bike 9 / 10**.

### Step 4: Duplicate Vehicle & Full-Capacity Rejection (~40 sec)
- Try entering `mh12ab1234` (or `MH 12 AB 1234`) as `Car`.
- Show the rejection error: `Vehicle MH12AB1234 is already parked inside the mall.`
- *(Optional fast fill or enter `CAR02`–`CAR10`)*: Fill remaining car slots `C02`–`C10`, then attempt `CAR11` (`Car`).
- Show the error: `All car parking slots are currently occupied.` while Bike slots remain available.

### Step 5: Editable Long-Stay Exit & Receipt (~45 sec)
- In **Vehicle Exit & Charge Calculation**, select `MH12AB1234 — Car (Slot C01)`.
- Highlight the prefilled `Exit Date & Time (IST)` (`datetime-local`) field.
- Edit the time manually to **2 hours and 15 minutes after** `MH12AB1234`'s entry time (for example, if entry was `09:50:00`, enter `12:05:00` on the same date).
- Click **Complete Exit & Calculate Charge**.
- Read out the **Parking Receipt**:
  - Vehicle: `MH12AB1234`, Slot: `C01`
  - Duration: `2 hours 15 minutes`
  - Billable Hours: `3 hours` (rounded up)
  - Final Charge: **Rs. 40** (`Rs. 20 + 2 x Rs. 10`)
- Confirm slot `C01` is now **Free** again in the table.

### Step 6: Logout & Manager Read-Only Permissions (~30 sec)
- Click **Logout** (POST request) and confirm return to `/login/`.
- Sign in as `manager` / `Manager@123`.
- Show the **Manager Dashboard**: `Read-Only Access` badge, summary counts, **Currently Parked Vehicles** table, and **All Parking Slots (Read-Only)** table with no entry/exit buttons.
- Type `http://127.0.0.1:8000/attendant/` directly in the address bar and press Enter -> show **403 Forbidden / Access Denied** proving backend enforcement.
- Click **Return to Manager Dashboard** and conclude the recording.
