"""Pricing and duration calculation helpers for Smart Parking Manager."""

import math
from datetime import datetime

FIRST_HOUR_CHARGE = 20
ADDITIONAL_HOUR_CHARGE = 10
MAX_CHARGE_PER_STAY = 100
SECONDS_PER_HOUR = 3600


def calculate_parking_charge(entry_time: datetime, exit_time: datetime) -> tuple[int, int]:
    """
    Calculate billable hours and final charge (in Rs.) for a parking stay.

    Pricing rules:
    - Rs. 20 for the first hour (zero-duration stays also count as 1 hour).
    - Rs. 10 for each additional hour (part hours count as full hours).
    - Maximum charge is Rs. 100 per parking stay (not per day).

    Args:
        entry_time: Timezone-aware datetime when the vehicle entered.
        exit_time: Timezone-aware datetime when the vehicle exited.

    Returns:
        (billable_hours, charge) as a tuple of two integers.
    """
    if exit_time < entry_time:
        raise ValueError("Exit time cannot be earlier than entry time.")

    duration_in_seconds = (exit_time - entry_time).total_seconds()
    billable_hours = max(1, math.ceil(duration_in_seconds / SECONDS_PER_HOUR))
    charge = min(
        MAX_CHARGE_PER_STAY,
        FIRST_HOUR_CHARGE + (billable_hours - 1) * ADDITIONAL_HOUR_CHARGE,
    )
    return billable_hours, charge


def format_duration(entry_time: datetime, exit_time: datetime) -> str:
    """Format the elapsed parking duration in human-readable hours/minutes/seconds."""
    if exit_time < entry_time:
        raise ValueError("Exit time cannot be earlier than entry time.")

    total_seconds = int((exit_time - entry_time).total_seconds())
    if total_seconds == 0:
        return "0 minutes"

    hours, remainder = divmod(total_seconds, SECONDS_PER_HOUR)
    minutes, seconds = divmod(remainder, 60)

    parts = []
    if hours:
        parts.append("1 hour" if hours == 1 else f"{hours} hours")
    if minutes:
        parts.append("1 minute" if minutes == 1 else f"{minutes} minutes")
    if seconds:
        parts.append("1 second" if seconds == 1 else f"{seconds} seconds")
    return " ".join(parts)
