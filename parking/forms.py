"""Django forms for authentication, vehicle entry, and vehicle exit."""

from django import forms
from django.core.exceptions import ValidationError

from .models import ParkingSlot
from .services import normalize_vehicle_number, to_kolkata_aware


class LoginForm(forms.Form):
    """Login form with trimmed username and password fields."""

    username = forms.CharField(
        max_length=150,
        label="Username",
        widget=forms.TextInput(
            attrs={
                "placeholder": "Enter username",
                "autocomplete": "username",
                "autofocus": True,
            }
        ),
        error_messages={"required": "Please enter your username."},
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Enter password",
                "autocomplete": "current-password",
            }
        ),
        error_messages={"required": "Please enter your password."},
    )

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        if not username:
            raise ValidationError("Please enter your username.")
        return username


class VehicleEntryForm(forms.Form):
    """Attendant form to record a vehicle entering the parking lot."""

    vehicle_number = forms.CharField(
        max_length=30,
        label="Vehicle Number",
        widget=forms.TextInput(
            attrs={
                "placeholder": "e.g. MH12AB1234",
                "autocomplete": "off",
            }
        ),
        error_messages={"required": "Please enter a vehicle number."},
    )
    vehicle_type = forms.ChoiceField(
        choices=ParkingSlot.VEHICLE_TYPE_CHOICES,
        label="Vehicle Type",
        widget=forms.Select(),
        error_messages={"required": "Please select a vehicle type."},
    )

    def clean_vehicle_number(self):
        raw_value = self.cleaned_data.get("vehicle_number", "")
        return normalize_vehicle_number(raw_value)


class VehicleExitForm(forms.Form):
    """Attendant form to close an active parking record and calculate charges."""

    record_id = forms.IntegerField(
        label="Currently Parked Vehicle",
        widget=forms.Select(),
        error_messages={
            "required": "Please select a parked vehicle to exit.",
            "invalid": "Invalid parked vehicle selection.",
        },
    )
    exit_time = forms.DateTimeField(
        label="Exit Date & Time (IST)",
        input_formats=["%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M:%S",
            attrs={"type": "datetime-local", "step": "1"},
        ),
        error_messages={
            "required": "Please enter an exit date and time.",
            "invalid": "Please enter a valid exit date and time.",
        },
    )

    def __init__(self, *args, active_records=None, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [("", "-- Select a parked vehicle --")]
        for record in active_records or []:
            label = (
                f"{record.vehicle_number} — {record.vehicle_type} "
                f"(Slot {record.slot.slot_number})"
            )
            choices.append((str(record.pk), label))
        self.fields["record_id"].widget.choices = choices

    def clean_exit_time(self):
        exit_dt = self.cleaned_data.get("exit_time")
        if exit_dt is None:
            raise ValidationError("Please enter an exit date and time.")
        return to_kolkata_aware(exit_dt)
