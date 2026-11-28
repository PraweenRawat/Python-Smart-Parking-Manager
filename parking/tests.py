"""Automated test suite for Smart Parking Manager."""

from datetime import datetime, timedelta
from io import StringIO
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import LoginAttempt, ParkingRecord, ParkingSlot, UserProfile
from .pricing import calculate_parking_charge, format_duration
from .services import LOCKOUT_DURATION, MAX_FAILED_LOGIN_ATTEMPTS

IST = ZoneInfo("Asia/Kolkata")
User = get_user_model()


class PricingCalculationTests(TestCase):
    """Verify all mandatory pricing boundaries, rounding, and the Rs. 100 stay cap."""

    def setUp(self):
        self.entry = datetime(2026, 11, 28, 9, 0, 0, tzinfo=IST)

    def test_mandatory_pricing_examples(self):
        cases = [
            (timedelta(minutes=0), 1, 20),
            (timedelta(minutes=30), 1, 20),
            (timedelta(minutes=60), 1, 20),
            (timedelta(minutes=61), 2, 30),
            (timedelta(hours=2), 2, 30),
            (timedelta(hours=2, minutes=1), 3, 40),
            (timedelta(hours=2, minutes=15), 3, 40),
            (timedelta(hours=8), 8, 90),
            (timedelta(hours=9), 9, 100),
            (timedelta(hours=12), 12, 100),
            (timedelta(hours=24), 24, 100),
        ]
        for delta, expected_hours, expected_charge in cases:
            with self.subTest(delta=delta):
                hours, charge = calculate_parking_charge(
                    self.entry, self.entry + delta
                )
                self.assertEqual(hours, expected_hours)
                self.assertEqual(charge, expected_charge)

    def test_negative_duration_raises_value_error(self):
        with self.assertRaises(ValueError):
            calculate_parking_charge(
                self.entry, self.entry - timedelta(minutes=1)
            )

    def test_format_duration_outputs_readable_strings(self):
        self.assertEqual(format_duration(self.entry, self.entry), "0 minutes")
        self.assertEqual(
            format_duration(self.entry, self.entry + timedelta(hours=2, minutes=15)),
            "2 hours 15 minutes",
        )


class SetupCommandTests(TestCase):
    """Verify management command creates demo data and stays idempotent."""

    def test_setup_demo_data_idempotency_and_preserves_operational_data(self):
        out_first = StringIO()
        call_command("setup_demo_data", stdout=out_first)

        self.assertEqual(ParkingSlot.objects.filter(vehicle_type="Car").count(), 10)
        self.assertEqual(ParkingSlot.objects.filter(vehicle_type="Bike").count(), 10)
        self.assertTrue(ParkingSlot.objects.filter(slot_number="C01").exists())
        self.assertTrue(ParkingSlot.objects.filter(slot_number="C10").exists())
        self.assertTrue(ParkingSlot.objects.filter(slot_number="B01").exists())
        self.assertTrue(ParkingSlot.objects.filter(slot_number="B10").exists())

        attendant = User.objects.get(username="attendant")
        manager = User.objects.get(username="manager")
        self.assertEqual(attendant.profile.role, UserProfile.ROLE_ATTENDANT)
        self.assertEqual(manager.profile.role, UserProfile.ROLE_MANAGER)
        # Ensure password is stored hashed, never plaintext
        self.assertNotEqual(attendant.password, "Attendant@123")
        self.assertTrue(attendant.check_password("Attendant@123"))

        # Add an active parking record and alter user first_name to verify non-overwrite
        slot_c01 = ParkingSlot.objects.get(slot_number="C01")
        ParkingRecord.objects.create(
            vehicle_number="DL01AB1234",
            vehicle_type="Car",
            slot=slot_c01,
            entry_time=timezone.now().replace(microsecond=0),
        )
        attendant.first_name = "CustomName"
        attendant.save()

        out_second = StringIO()
        call_command("setup_demo_data", stdout=out_second)

        self.assertEqual(ParkingSlot.objects.count(), 20)
        self.assertEqual(User.objects.count(), 2)
        self.assertEqual(ParkingRecord.objects.filter(exit_time__isnull=True).count(), 1)
        attendant.refresh_from_db()
        self.assertEqual(attendant.first_name, "CustomName")


class BaseDemoTestCase(TestCase):
    """Shared fixture setup using the demo command for view and workflow tests."""

    def setUp(self):
        call_command("setup_demo_data", stdout=StringIO())
        self.client = Client()
        self.login_url = reverse("login")
        self.logout_url = reverse("logout")
        self.attendant_url = reverse("attendant_dashboard")
        self.manager_url = reverse("manager_dashboard")
        self.entry_url = reverse("vehicle_entry")
        self.exit_url = reverse("vehicle_exit")


class AuthenticationAndLockoutTests(BaseDemoTestCase):
    """Test login, failure messages, server-side 3-strike lockout, expiry, and logout."""

    def test_valid_logins_redirect_to_role_dashboards(self):
        resp_att = self.client.post(
            self.login_url,
            {"username": "attendant", "password": "Attendant@123"},
        )
        self.assertRedirects(resp_att, self.attendant_url)

        self.client.post(self.logout_url)

        resp_mgr = self.client.post(
            self.login_url,
            {"username": "manager", "password": "Manager@123"},
        )
        self.assertRedirects(resp_mgr, self.manager_url)

    def test_incorrect_login_shows_error_and_resets_after_success(self):
        resp1 = self.client.post(
            self.login_url, {"username": "attendant", "password": "wrong"}
        )
        self.assertEqual(resp1.status_code, 200)
        self.assertContains(resp1, "2 attempts remaining")

        # Succeeding on attempt 2 should reset failed_attempts to 0
        resp2 = self.client.post(
            self.login_url,
            {"username": "attendant", "password": "Attendant@123"},
        )
        self.assertRedirects(resp2, self.attendant_url)
        attempt = LoginAttempt.objects.get(username="attendant")
        self.assertEqual(attempt.failed_attempts, 0)
        self.assertIsNone(attempt.locked_until)

    def test_lockout_after_3_failures_cannot_be_bypassed_by_new_session(self):
        for i in range(MAX_FAILED_LOGIN_ATTEMPTS):
            resp = self.client.post(
                self.login_url, {"username": "attendant", "password": "wrong"}
            )
            self.assertEqual(resp.status_code, 200)

        self.assertContains(resp, "locked for 5 minutes")

        # Even with the CORRECT password and a brand-new Client (new session), block holds
        fresh_client = Client()
        blocked_resp = fresh_client.post(
            self.login_url,
            {"username": "attendant", "password": "Attendant@123"},
        )
        self.assertEqual(blocked_resp.status_code, 200)
        self.assertContains(blocked_resp, "temporarily blocked")
        self.assertNotIn("_auth_user_id", fresh_client.session)

    def test_login_succeeds_and_counter_resets_after_lockout_expiry(self):
        for _ in range(MAX_FAILED_LOGIN_ATTEMPTS):
            self.client.post(
                self.login_url, {"username": "attendant", "password": "wrong"}
            )

        attempt = LoginAttempt.objects.get(username="attendant")
        attempt.locked_until = timezone.now() - timedelta(seconds=1)
        attempt.save()

        # Verify expired lockout resets failure count even before new login succeeds
        resp_wrong = self.client.post(
            self.login_url, {"username": "attendant", "password": "wrong"}
        )
        self.assertContains(resp_wrong, "2 attempts remaining")

        resp_ok = self.client.post(
            self.login_url,
            {"username": "attendant", "password": "Attendant@123"},
        )
        self.assertRedirects(resp_ok, self.attendant_url)
        attempt.refresh_from_db()
        self.assertEqual(attempt.failed_attempts, 0)
        self.assertIsNone(attempt.locked_until)

    def test_protected_pages_and_post_only_logout(self):
        for url in [self.attendant_url, self.manager_url, self.entry_url, self.exit_url]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn(self.login_url, resp.url)

        self.client.login(username="attendant", password="Attendant@123")

        # GET logout must be rejected (405) and session must stay active
        get_logout = self.client.get(self.logout_url)
        self.assertEqual(get_logout.status_code, 405)
        self.assertEqual(self.client.get(self.attendant_url).status_code, 200)

        # POST logout clears session and returns to login
        post_logout = self.client.post(self.logout_url)
        self.assertRedirects(post_logout, self.login_url)
        after_logout = self.client.get(self.attendant_url)
        self.assertEqual(after_logout.status_code, 302)
        self.assertIn(self.login_url, after_logout.url)


class RolePermissionTests(BaseDemoTestCase):
    """Verify backend role enforcement against direct URLs and crafted POST requests."""

    def test_manager_cannot_access_attendant_routes_or_mutate_parking(self):
        self.client.login(username="manager", password="Manager@123")

        self.assertEqual(self.client.get(self.attendant_url).status_code, 403)
        self.assertEqual(
            self.client.post(
                self.entry_url,
                {"vehicle_number": "MH12AB1234", "vehicle_type": "Car"},
            ).status_code,
            403,
        )
        self.assertEqual(ParkingRecord.objects.count(), 0)

        # Seed an active record and verify manager cannot exit it via crafted POST
        slot = ParkingSlot.objects.get(slot_number="C01")
        record = ParkingRecord.objects.create(
            vehicle_number="MH12AB1234",
            vehicle_type="Car",
            slot=slot,
            entry_time=timezone.now().replace(microsecond=0),
        )
        exit_resp = self.client.post(
            self.exit_url,
            {
                "record_id": record.pk,
                "exit_time": "2026-11-28T12:00:00",
            },
        )
        self.assertEqual(exit_resp.status_code, 403)
        record.refresh_from_db()
        self.assertIsNone(record.exit_time)

    def test_attendant_cannot_access_manager_dashboard(self):
        self.client.login(username="attendant", password="Attendant@123")
        self.assertEqual(self.client.get(self.manager_url).status_code, 403)


class ParkingWorkflowTests(BaseDemoTestCase):
    """Test vehicle entry allocation, normalization, duplicates, full capacity, exits, and counts."""

    def setUp(self):
        super().setUp()
        self.client.login(username="attendant", password="Attendant@123")

    def test_first_free_slot_allocation_and_reallocation_after_exit(self):
        self.client.post(
            self.entry_url,
            {"vehicle_number": "MH12AA1111", "vehicle_type": "Car"},
        )
        self.client.post(
            self.entry_url,
            {"vehicle_number": "MH12AA2222", "vehicle_type": "Car"},
        )
        self.client.post(
            self.entry_url,
            {"vehicle_number": "MH12BB1111", "vehicle_type": "Bike"},
        )

        rec1 = ParkingRecord.objects.get(vehicle_number="MH12AA1111")
        rec2 = ParkingRecord.objects.get(vehicle_number="MH12AA2222")
        rec3 = ParkingRecord.objects.get(vehicle_number="MH12BB1111")
        self.assertEqual(rec1.slot.slot_number, "C01")
        self.assertEqual(rec2.slot.slot_number, "C02")
        self.assertEqual(rec3.slot.slot_number, "B01")

        # Exit C01, then a new car must reuse C01 (first free slot by slot number)
        exit_dt = timezone.localtime(rec1.entry_time, IST) + timedelta(minutes=30)
        self.client.post(
            self.exit_url,
            {
                "record_id": rec1.pk,
                "exit_time": exit_dt.strftime("%Y-%m-%dT%H:%M:%S"),
            },
        )
        self.client.post(
            self.entry_url,
            {"vehicle_number": "MH12AA3333", "vehicle_type": "Car"},
        )
        rec4 = ParkingRecord.objects.get(
            vehicle_number="MH12AA3333", exit_time__isnull=True
        )
        self.assertEqual(rec4.slot.slot_number, "C01")

    def test_duplicate_vehicle_rejected_across_casing_and_spacing(self):
        resp_ok = self.client.post(
            self.entry_url,
            {"vehicle_number": "  ka 01  ab 1234 ", "vehicle_type": "Car"},
            follow=True,
        )
        self.assertContains(resp_ok, "KA01AB1234")
        self.assertContains(resp_ok, "C01")

        for variant in ["KA01AB1234", "ka01ab1234", "ka  01 ab   1234"]:
            resp_dup = self.client.post(
                self.entry_url,
                {"vehicle_number": variant, "vehicle_type": "Car"},
            )
            self.assertEqual(resp_dup.status_code, 200)
            self.assertContains(resp_dup, "already parked")

        self.assertEqual(ParkingRecord.objects.filter(exit_time__isnull=True).count(), 1)

    def test_invalid_vehicle_numbers_rejected(self):
        for bad_input in ["", "   ", "---", "A", "KA@01!"]:
            resp = self.client.post(
                self.entry_url,
                {"vehicle_number": bad_input, "vehicle_type": "Car"},
            )
            self.assertEqual(resp.status_code, 200)
        self.assertEqual(ParkingRecord.objects.count(), 0)

    def test_full_capacity_rejection_by_vehicle_type(self):
        for i in range(1, 11):
            self.client.post(
                self.entry_url,
                {"vehicle_number": f"CAR{i:02d}", "vehicle_type": "Car"},
            )

        full_resp = self.client.post(
            self.entry_url,
            {"vehicle_number": "CAR11", "vehicle_type": "Car"},
        )
        self.assertEqual(full_resp.status_code, 200)
        self.assertContains(full_resp, "All car parking slots are currently occupied.")
        self.assertEqual(ParkingRecord.objects.filter(vehicle_type="Car").count(), 10)

        # Bike slots are still free and unaffected
        bike_resp = self.client.post(
            self.entry_url,
            {"vehicle_number": "BIKE01", "vehicle_type": "Bike"},
            follow=True,
        )
        self.assertContains(bike_resp, "B01")

    def test_database_constraints_prevent_duplicate_active_slot_or_vehicle(self):
        slot = ParkingSlot.objects.get(slot_number="C01")
        now = timezone.now().replace(microsecond=0)
        ParkingRecord.objects.create(
            vehicle_number="DL09CC0001",
            vehicle_type="Car",
            slot=slot,
            entry_time=now,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ParkingRecord.objects.create(
                    vehicle_number="DL09CC0002",
                    vehicle_type="Car",
                    slot=slot,
                    entry_time=now,
                )

        slot2 = ParkingSlot.objects.get(slot_number="C02")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ParkingRecord.objects.create(
                    vehicle_number="DL09CC0001",
                    vehicle_type="Car",
                    slot=slot2,
                    entry_time=now,
                )

    def test_exit_invalid_time_receipt_frees_slot_and_prevents_repeated_exit(self):
        slot = ParkingSlot.objects.get(slot_number="C01")
        entry_time = datetime(2026, 11, 28, 10, 0, 0, tzinfo=IST)
        record = ParkingRecord.objects.create(
            vehicle_number="MH14XY9999",
            vehicle_type="Car",
            slot=slot,
            entry_time=entry_time,
        )

        # Earlier exit time must be rejected
        bad_exit = self.client.post(
            self.exit_url,
            {
                "record_id": record.pk,
                "exit_time": "2026-11-28T09:55:00",
            },
        )
        self.assertEqual(bad_exit.status_code, 200)
        self.assertContains(bad_exit, "Exit time cannot be earlier than entry time.")
        record.refresh_from_db()
        self.assertIsNone(record.exit_time)

        # Valid 2h 15m stay -> 3 billable hours -> Rs. 40
        ok_exit = self.client.post(
            self.exit_url,
            {
                "record_id": record.pk,
                "exit_time": "2026-11-28T12:15:00",
            },
            follow=True,
        )
        self.assertContains(ok_exit, "Parking Receipt")
        self.assertContains(ok_exit, "MH14XY9999")
        self.assertContains(ok_exit, "2 hours 15 minutes")
        self.assertContains(ok_exit, "3 hours")
        self.assertContains(ok_exit, "Rs. 40")

        record.refresh_from_db()
        self.assertIsNotNone(record.exit_time)
        self.assertEqual(record.final_charge, 40)
        self.assertFalse(slot.is_occupied)

        # Repeated exit submission for same record_id must be rejected
        repeat_exit = self.client.post(
            self.exit_url,
            {
                "record_id": record.pk,
                "exit_time": "2026-11-28T13:00:00",
            },
        )
        self.assertEqual(repeat_exit.status_code, 200)
        self.assertContains(repeat_exit, "not currently parked or has already exited")
        record.refresh_from_db()
        self.assertEqual(record.final_charge, 40)

    def test_dashboard_counts_accurate_for_attendant_and_manager(self):
        self.client.post(
            self.entry_url, {"vehicle_number": "KA01C1", "vehicle_type": "Car"}
        )
        self.client.post(
            self.entry_url, {"vehicle_number": "KA01C2", "vehicle_type": "Car"}
        )
        self.client.post(
            self.entry_url, {"vehicle_number": "KA01B1", "vehicle_type": "Bike"}
        )

        att_resp = self.client.get(self.attendant_url)
        self.assertEqual(att_resp.context["total_slots"], 20)
        self.assertEqual(att_resp.context["free_slots"], 17)
        self.assertEqual(att_resp.context["occupied_slots"], 3)
        self.assertEqual(att_resp.context["car_free"], 8)
        self.assertEqual(att_resp.context["bike_free"], 9)

        self.client.post(self.logout_url)
        self.client.login(username="manager", password="Manager@123")
        mgr_resp = self.client.get(self.manager_url)
        self.assertEqual(mgr_resp.status_code, 200)
        self.assertEqual(mgr_resp.context["total_slots"], 20)
        self.assertEqual(mgr_resp.context["free_slots"], 17)
        self.assertEqual(mgr_resp.context["occupied_slots"], 3)
        self.assertContains(mgr_resp, "KA01C1")
        self.assertContains(mgr_resp, "KA01B1")
        self.assertNotContains(mgr_resp, "Park Vehicle")
