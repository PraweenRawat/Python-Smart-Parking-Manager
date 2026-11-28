"""Idempotent management command to seed demonstration parking slots and user accounts."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from parking.models import ParkingSlot, UserProfile

DEMO_USERS = [
    {
        "username": "attendant",
        "password": "Attendant@123",
        "first_name": "Rohan",
        "last_name": "Verma",
        "role": UserProfile.ROLE_ATTENDANT,
    },
    {
        "username": "manager",
        "password": "Manager@123",
        "first_name": "Ananya",
        "last_name": "Sharma",
        "role": UserProfile.ROLE_MANAGER,
    },
]

# Demonstration defaults: 10 car slots (C01-C10) and 10 bike slots (B01-B10).
CAR_SLOT_COUNT = 10
BIKE_SLOT_COUNT = 10


class Command(BaseCommand):
    help = (
        "Create default demo slots (C01-C10, B01-B10) and demo attendant/manager accounts "
        "without duplicating or overwriting existing data."
    )

    def handle(self, *args, **options):
        created_slots = 0
        created_users = 0

        User = get_user_model()

        with transaction.atomic():
            for index in range(1, CAR_SLOT_COUNT + 1):
                slot_number = f"C{index:02d}"
                _, created = ParkingSlot.objects.get_or_create(
                    slot_number=slot_number,
                    defaults={"vehicle_type": ParkingSlot.VEHICLE_CAR},
                )
                if created:
                    created_slots += 1

            for index in range(1, BIKE_SLOT_COUNT + 1):
                slot_number = f"B{index:02d}"
                _, created = ParkingSlot.objects.get_or_create(
                    slot_number=slot_number,
                    defaults={"vehicle_type": ParkingSlot.VEHICLE_BIKE},
                )
                if created:
                    created_slots += 1

            for user_spec in DEMO_USERS:
                user, user_created = User.objects.get_or_create(
                    username=user_spec["username"],
                    defaults={
                        "first_name": user_spec["first_name"],
                        "last_name": user_spec["last_name"],
                    },
                )
                if user_created:
                    # Use set_password so Django stores a salted cryptographic hash.
                    user.set_password(user_spec["password"])
                    user.save()
                    created_users += 1

                # Create missing profile only if absent; never overwrite existing roles.
                UserProfile.objects.get_or_create(
                    user=user,
                    defaults={"role": user_spec["role"]},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo setup complete: {created_slots} slot(s) created, "
                f"{created_users} user account(s) created. "
                f"Existing slots, accounts, and parking records were preserved."
            )
        )
