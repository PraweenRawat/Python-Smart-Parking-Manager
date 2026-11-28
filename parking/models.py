"""Database models for the Smart Parking Manager application."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class UserProfile(models.Model):
    """Stores the application role (Attendant or Manager) for each Django user."""

    ROLE_ATTENDANT = "attendant"
    ROLE_MANAGER = "manager"
    ROLE_CHOICES = [
        (ROLE_ATTENDANT, "Attendant"),
        (ROLE_MANAGER, "Manager"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


class LoginAttempt(models.Model):
    """Tracks consecutive failed login attempts and server-side lockout expiry per username."""

    username = models.CharField(max_length=150, unique=True)
    failed_attempts = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def is_locked(self, now=None):
        """Return True if the account is currently within its lockout window."""
        current_time = now or timezone.now()
        return self.locked_until is not None and current_time < self.locked_until

    def __str__(self):
        return f"{self.username}: {self.failed_attempts} failure(s)"


class ParkingSlot(models.Model):
    """Represents a physical parking slot in the shopping mall."""

    VEHICLE_CAR = "Car"
    VEHICLE_BIKE = "Bike"
    VEHICLE_TYPE_CHOICES = [
        (VEHICLE_CAR, "Car"),
        (VEHICLE_BIKE, "Bike"),
    ]

    slot_number = models.CharField(max_length=10, unique=True)
    vehicle_type = models.CharField(max_length=10, choices=VEHICLE_TYPE_CHOICES)

    class Meta:
        # Show Car slots (C01-C10) followed by Bike slots (B01-B10) in consistent order.
        ordering = ["-vehicle_type", "slot_number"]

    @property
    def active_record(self):
        """Derive occupancy from active ParkingRecord rows to avoid stale status flags."""
        return self.records.filter(exit_time__isnull=True).first()

    @property
    def is_occupied(self):
        """Return True when this slot has an active (unclosed) parking record."""
        return self.records.filter(exit_time__isnull=True).exists()

    def __str__(self):
        return f"{self.slot_number} ({self.vehicle_type})"


class ParkingRecord(models.Model):
    """Stores each vehicle's parking stay. An active record has exit_time=None."""

    vehicle_number = models.CharField(max_length=20)
    vehicle_type = models.CharField(max_length=10, choices=ParkingSlot.VEHICLE_TYPE_CHOICES)
    slot = models.ForeignKey(
        ParkingSlot,
        on_delete=models.PROTECT,
        related_name="records",
    )
    entry_time = models.DateTimeField()
    exit_time = models.DateTimeField(null=True, blank=True)
    final_charge = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-entry_time"]
        constraints = [
            # Partial unique indexes prevent double-booking a slot or vehicle while active.
            models.UniqueConstraint(
                fields=["slot"],
                condition=models.Q(exit_time__isnull=True),
                name="unique_active_slot",
            ),
            models.UniqueConstraint(
                fields=["vehicle_number"],
                condition=models.Q(exit_time__isnull=True),
                name="unique_active_vehicle",
            ),
        ]

    @property
    def is_active(self):
        """Return True when the vehicle has not yet exited."""
        return self.exit_time is None

    def __str__(self):
        status = "Active" if self.is_active else f"Exited (Rs. {self.final_charge})"
        return f"{self.vehicle_number} @ {self.slot.slot_number} [{status}]"
