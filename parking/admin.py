"""Admin configuration for Smart Parking Manager models."""

from django.contrib import admin

from .models import LoginAttempt, ParkingRecord, ParkingSlot, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)


@admin.register(LoginAttempt)
class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = ("username", "failed_attempts", "locked_until", "updated_at")
    search_fields = ("username",)


@admin.register(ParkingSlot)
class ParkingSlotAdmin(admin.ModelAdmin):
    list_display = ("slot_number", "vehicle_type")
    list_filter = ("vehicle_type",)
    ordering = ("-vehicle_type", "slot_number")


@admin.register(ParkingRecord)
class ParkingRecordAdmin(admin.ModelAdmin):
    list_display = (
        "vehicle_number",
        "vehicle_type",
        "slot",
        "entry_time",
        "exit_time",
        "final_charge",
    )
    list_filter = ("vehicle_type",)
    search_fields = ("vehicle_number", "slot__slot_number")
