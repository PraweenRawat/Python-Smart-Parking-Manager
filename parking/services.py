"""Business logic and database transaction helpers for Smart Parking Manager."""

import math
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import LoginAttempt, ParkingRecord, ParkingSlot, UserProfile
from .pricing import calculate_parking_charge, format_duration

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")
MAX_FAILED_LOGIN_ATTEMPTS = 3
# Assumption: Lockout lasts 5 minutes since the specification does not dictate a duration.
LOCKOUT_DURATION = timedelta(minutes=5)


def to_kolkata_aware(dt: datetime) -> datetime:
    """Interpret naive datetimes in Asia/Kolkata and return an aware datetime in IST."""
    if timezone.is_naive(dt):
        return timezone.make_aware(dt, KOLKATA_TZ)
    return dt.astimezone(KOLKATA_TZ)


def current_kolkata_input_value() -> str:
    """Return current Asia/Kolkata time formatted for an HTML datetime-local input."""
    now_ist = timezone.localtime(timezone.now(), KOLKATA_TZ)
    return now_ist.strftime("%Y-%m-%dT%H:%M:%S")


def normalize_vehicle_number(raw_value: str) -> str:
    """
    Normalize a vehicle registration string and validate basic safety/readability rules.

    Removes all whitespace (leading, trailing, and internal) and converts to uppercase so
    spacing variations like 'MH 12  AB 1234' and 'mh12ab1234' cannot bypass duplicate checks.
    """
    if raw_value is None:
        raise ValidationError("Please enter a vehicle number.")

    normalized = re.sub(r"\s+", "", raw_value).upper()
    if not normalized:
        raise ValidationError("Vehicle number cannot be empty.")

    if len(normalized) < 2 or len(normalized) > 20:
        raise ValidationError("Vehicle number must be between 2 and 20 characters.")

    if not re.fullmatch(r"[A-Z0-9-]+", normalized) or not any(ch.isalnum() for ch in normalized):
        raise ValidationError(
            "Vehicle number may only contain letters, digits, and hyphens."
        )

    return normalized


def get_user_role(user) -> str | None:
    """Return 'attendant', 'manager', or None if the user has no assigned profile."""
    if not user or not user.is_authenticated:
        return None
    try:
        return user.profile.role
    except UserProfile.DoesNotExist:
        return None


def _format_remaining_lockout(locked_until: datetime, now: datetime) -> str:
    """Return a clear remaining-time text such as '5 minutes' or '2 minutes 30 seconds'."""
    remaining_seconds = max(1, math.ceil((locked_until - now).total_seconds()))
    minutes, seconds = divmod(remaining_seconds, 60)
    if minutes and seconds:
        min_label = "1 minute" if minutes == 1 else f"{minutes} minutes"
        sec_label = "1 second" if seconds == 1 else f"{seconds} seconds"
        return f"{min_label} {sec_label}"
    if minutes:
        return "1 minute" if minutes == 1 else f"{minutes} minutes"
    return "1 second" if seconds == 1 else f"{seconds} seconds"


def authenticate_with_lockout(request, username: str, password: str):
    """
    Authenticate a user while enforcing server-side 3-failure / 5-minute lockout.

    Returns:
        (user, error_message): On success, (User, None). On failure/lockout, (None, str).
    """
    cleaned_username = (username or "").strip()
    attempt_key = cleaned_username.lower()
    now = timezone.now()

    with transaction.atomic():
        attempt, _ = LoginAttempt.objects.get_or_create(username=attempt_key)

        # Reject immediately if currently locked out, even if the correct password is entered.
        if attempt.locked_until is not None:
            if now < attempt.locked_until:
                remaining_text = _format_remaining_lockout(attempt.locked_until, now)
                return (
                    None,
                    f"Login is temporarily blocked for '{cleaned_username}' after "
                    f"{MAX_FAILED_LOGIN_ATTEMPTS} consecutive failed attempts. "
                    f"Please try again in {remaining_text}.",
                )
            # Lockout has expired: reset stored failure counters before checking credentials.
            attempt.failed_attempts = 0
            attempt.locked_until = None
            attempt.save(update_fields=["failed_attempts", "locked_until", "updated_at"])

        user = authenticate(request, username=cleaned_username, password=password)
        if user is not None and user.is_active:
            if get_user_role(user) is None:
                return (
                    None,
                    "Your account does not have an assigned role (Attendant or Manager). "
                    "Please contact the administrator.",
                )
            attempt.failed_attempts = 0
            attempt.locked_until = None
            attempt.save(update_fields=["failed_attempts", "locked_until", "updated_at"])
            return user, None

        attempt.failed_attempts += 1
        if attempt.failed_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
            attempt.locked_until = now + LOCKOUT_DURATION
            attempt.save(update_fields=["failed_attempts", "locked_until", "updated_at"])
            return (
                None,
                f"Invalid username or password. Account '{cleaned_username}' is now locked "
                f"for 5 minutes after {MAX_FAILED_LOGIN_ATTEMPTS} consecutive failed attempts.",
            )

        remaining_attempts = MAX_FAILED_LOGIN_ATTEMPTS - attempt.failed_attempts
        attempt.save(update_fields=["failed_attempts", "updated_at"])
        attempt_word = "attempt" if remaining_attempts == 1 else "attempts"
        return (
            None,
            f"Invalid username or password. {remaining_attempts} {attempt_word} remaining "
            f"before a 5-minute lockout.",
        )


def process_vehicle_entry(vehicle_number: str, vehicle_type: str) -> ParkingRecord:
    """
    Validate input, allocate the first free matching slot, and create an active ParkingRecord.
    Wrapped in a transaction so concurrent entries cannot double-book a slot or vehicle.
    """
    normalized_number = normalize_vehicle_number(vehicle_number)

    if vehicle_type not in (ParkingSlot.VEHICLE_CAR, ParkingSlot.VEHICLE_BIKE):
        raise ValidationError("Please select a valid vehicle type (Car or Bike).")

    with transaction.atomic():
        if ParkingRecord.objects.filter(
            vehicle_number=normalized_number,
            exit_time__isnull=True,
        ).exists():
            raise ValidationError(
                f"Vehicle {normalized_number} is already parked inside the mall."
            )

        occupied_slot_ids = ParkingRecord.objects.filter(
            exit_time__isnull=True,
        ).values("slot_id")

        first_free_slot = (
            ParkingSlot.objects.filter(vehicle_type=vehicle_type)
            .exclude(pk__in=occupied_slot_ids)
            .order_by("slot_number")
            .first()
        )
        if first_free_slot is None:
            raise ValidationError(
                f"All {vehicle_type.lower()} parking slots are currently occupied."
            )

        # Truncate microseconds so entry_time matches second-precision datetime-local inputs.
        entry_time = timezone.now().replace(microsecond=0)

        try:
            record = ParkingRecord.objects.create(
                vehicle_number=normalized_number,
                vehicle_type=vehicle_type,
                slot=first_free_slot,
                entry_time=entry_time,
            )
        except IntegrityError as exc:
            raise ValidationError(
                "Could not complete vehicle entry because the vehicle or slot is already active."
            ) from exc

    return record


def process_vehicle_exit(record_id: int, exit_time: datetime) -> ParkingRecord:
    """
    Close an active ParkingRecord, compute and persist its charge, and free its slot.
    """
    aware_exit_time = to_kolkata_aware(exit_time)

    with transaction.atomic():
        record = (
            ParkingRecord.objects.select_related("slot")
            .filter(pk=record_id)
            .first()
        )
        if record is None or record.exit_time is not None:
            raise ValidationError(
                "This vehicle is not currently parked or has already exited."
            )

        if aware_exit_time < record.entry_time:
            raise ValidationError("Exit time cannot be earlier than entry time.")

        _, charge = calculate_parking_charge(record.entry_time, aware_exit_time)

        # Atomic conditional update prevents double-charging on repeated or concurrent POSTs.
        updated_rows = ParkingRecord.objects.filter(
            pk=record.pk,
            exit_time__isnull=True,
        ).update(
            exit_time=aware_exit_time,
            final_charge=charge,
        )
        if updated_rows == 0:
            raise ValidationError(
                "This vehicle has already exited. Duplicate exit request rejected."
            )

        record.refresh_from_db()

    return record


def build_receipt_context(record: ParkingRecord) -> dict:
    """Build display-ready receipt details for a completed ParkingRecord."""
    entry_ist = timezone.localtime(record.entry_time, KOLKATA_TZ)
    exit_ist = timezone.localtime(record.exit_time, KOLKATA_TZ)
    billable_hours, calculated_charge = calculate_parking_charge(
        record.entry_time, record.exit_time
    )
    return {
        "record_id": record.pk,
        "vehicle_number": record.vehicle_number,
        "vehicle_type": record.vehicle_type,
        "slot_number": record.slot.slot_number,
        "entry_time": entry_ist,
        "exit_time": exit_ist,
        "duration": format_duration(record.entry_time, record.exit_time),
        "billable_hours": billable_hours,
        "final_charge": (
            record.final_charge if record.final_charge is not None else calculated_charge
        ),
    }


def get_dashboard_summary() -> dict:
    """Fetch all slots and active records in two queries and compute dashboard statistics."""
    slots = list(ParkingSlot.objects.all().order_by("-vehicle_type", "slot_number"))
    active_records = list(
        ParkingRecord.objects.filter(exit_time__isnull=True)
        .select_related("slot")
        .order_by("slot__slot_number")
    )
    active_by_slot_id = {record.slot_id: record for record in active_records}

    slot_rows = []
    car_total = car_occupied = 0
    bike_total = bike_occupied = 0

    for slot in slots:
        active_record = active_by_slot_id.get(slot.id)
        is_occupied = active_record is not None
        slot_rows.append(
            {
                "slot": slot,
                "is_occupied": is_occupied,
                "active_record": active_record,
            }
        )
        if slot.vehicle_type == ParkingSlot.VEHICLE_CAR:
            car_total += 1
            if is_occupied:
                car_occupied += 1
        elif slot.vehicle_type == ParkingSlot.VEHICLE_BIKE:
            bike_total += 1
            if is_occupied:
                bike_occupied += 1

    total_slots = len(slots)
    occupied_slots = len(active_records)
    free_slots = total_slots - occupied_slots

    return {
        "slot_rows": slot_rows,
        "active_records": active_records,
        "total_slots": total_slots,
        "occupied_slots": occupied_slots,
        "free_slots": free_slots,
        "car_total": car_total,
        "car_occupied": car_occupied,
        "car_free": car_total - car_occupied,
        "bike_total": bike_total,
        "bike_occupied": bike_occupied,
        "bike_free": bike_total - bike_occupied,
    }
