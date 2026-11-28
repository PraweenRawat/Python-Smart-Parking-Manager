"""Views and role-based access control for Smart Parking Manager."""

from functools import wraps

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .forms import LoginForm, VehicleEntryForm, VehicleExitForm
from .models import ParkingRecord, UserProfile
from .services import (
    KOLKATA_TZ,
    authenticate_with_lockout,
    build_receipt_context,
    current_kolkata_input_value,
    get_dashboard_summary,
    get_user_role,
    process_vehicle_entry,
    process_vehicle_exit,
)


def _redirect_for_role(role: str):
    """Return the dashboard redirect response for an authenticated user's role."""
    if role == UserProfile.ROLE_ATTENDANT:
        return redirect("attendant_dashboard")
    if role == UserProfile.ROLE_MANAGER:
        return redirect("manager_dashboard")
    return None


def role_required(required_role: str):
    """
    Ensure the user is authenticated AND holds the required role.
    Enforces authorization in the backend regardless of UI buttons or URL crafting.
    """

    def decorator(view_func):
        @login_required(login_url="login")
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if get_user_role(request.user) != required_role:
                raise PermissionDenied(
                    "You do not have permission to perform this action."
                )
            return view_func(request, *args, **kwargs)

        return _wrapped_view

    return decorator


@require_GET
def home_view(request):
    """Redirect visitors to login or to their role-specific dashboard."""
    if not request.user.is_authenticated:
        return redirect("login")

    role_redirect = _redirect_for_role(get_user_role(request.user))
    if role_redirect is not None:
        return role_redirect

    logout(request)
    messages.error(
        request,
        "Your account does not have a valid role. Please sign in with a valid role account.",
    )
    return redirect("login")


def login_view(request):
    """Render login page and authenticate credentials with server-side 3-attempt lockout."""
    if request.user.is_authenticated:
        role_redirect = _redirect_for_role(get_user_role(request.user))
        if role_redirect is not None:
            return role_redirect
        logout(request)

    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data["username"]
            password = form.cleaned_data["password"]
            user, error_message = authenticate_with_lockout(
                request, username, password
            )
            if user is not None:
                login(request, user)
                return _redirect_for_role(get_user_role(user))
            form.add_error(None, error_message)
    else:
        form = LoginForm()

    return render(request, "parking/login.html", {"form": form})


@require_POST
def logout_view(request):
    """Terminate the user's session via POST and return to the login page."""
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect("login")


def _render_attendant_dashboard(
    request,
    entry_form=None,
    exit_form=None,
    summary=None,
):
    """Build shared context and render the attendant workspace."""
    dashboard_summary = summary or get_dashboard_summary()

    if entry_form is None:
        entry_form = VehicleEntryForm()
    if exit_form is None:
        exit_form = VehicleExitForm(
            active_records=dashboard_summary["active_records"],
            initial={"exit_time": current_kolkata_input_value()},
        )

    receipt = None
    receipt_param = request.GET.get("receipt")
    if receipt_param and receipt_param.isdigit():
        completed_record = (
            ParkingRecord.objects.select_related("slot")
            .filter(pk=int(receipt_param), exit_time__isnull=False)
            .first()
        )
        if completed_record is not None:
            receipt = build_receipt_context(completed_record)

    context = {
        **dashboard_summary,
        "entry_form": entry_form,
        "exit_form": exit_form,
        "receipt": receipt,
        "user_role_label": "Attendant",
    }
    return render(request, "parking/attendant_dashboard.html", context)


@role_required(UserProfile.ROLE_ATTENDANT)
@require_GET
def attendant_dashboard_view(request):
    """Display attendant dashboard with slot availability, entry/exit forms, and receipt."""
    return _render_attendant_dashboard(request)


@role_required(UserProfile.ROLE_ATTENDANT)
@require_POST
def vehicle_entry_view(request):
    """Handle attendant POST request to park a vehicle in the first free slot."""
    entry_form = VehicleEntryForm(request.POST)
    if entry_form.is_valid():
        try:
            record = process_vehicle_entry(
                vehicle_number=entry_form.cleaned_data["vehicle_number"],
                vehicle_type=entry_form.cleaned_data["vehicle_type"],
            )
        except ValidationError as exc:
            for msg in exc.messages:
                entry_form.add_error(None, msg)
        else:
            entry_ist = timezone.localtime(record.entry_time, KOLKATA_TZ).strftime(
                "%d %b %Y, %I:%M:%S %p"
            )
            messages.success(
                request,
                f"Entry confirmed: {record.vehicle_number} ({record.vehicle_type}) "
                f"assigned to slot {record.slot.slot_number} at {entry_ist} IST.",
            )
            return redirect("attendant_dashboard")

    return _render_attendant_dashboard(request, entry_form=entry_form)


@role_required(UserProfile.ROLE_ATTENDANT)
@require_POST
def vehicle_exit_view(request):
    """Handle attendant POST request to exit a vehicle, charge stay, and show receipt."""
    summary = get_dashboard_summary()
    exit_form = VehicleExitForm(
        request.POST,
        active_records=summary["active_records"],
    )
    if exit_form.is_valid():
        try:
            record = process_vehicle_exit(
                record_id=exit_form.cleaned_data["record_id"],
                exit_time=exit_form.cleaned_data["exit_time"],
            )
        except ValidationError as exc:
            for msg in exc.messages:
                exit_form.add_error(None, msg)
        else:
            messages.success(
                request,
                f"Exit completed for {record.vehicle_number}. "
                f"Slot {record.slot.slot_number} is now free. "
                f"Final charge: Rs. {record.final_charge}.",
            )
            return redirect(f"{reverse('attendant_dashboard')}?receipt={record.pk}")

    return _render_attendant_dashboard(request, exit_form=exit_form, summary=summary)


@role_required(UserProfile.ROLE_MANAGER)
@require_GET
def manager_dashboard_view(request):
    """Display the read-only manager overview of slots and currently parked vehicles."""
    summary = get_dashboard_summary()
    context = {
        **summary,
        "user_role_label": "Manager",
    }
    return render(request, "parking/manager_dashboard.html", context)


def permission_denied_view(request, exception=None):
    """Render a clear HTTP 403 page when a user accesses an unauthorized URL."""
    role = get_user_role(request.user)
    role_label = (
        "Attendant"
        if role == UserProfile.ROLE_ATTENDANT
        else ("Manager" if role == UserProfile.ROLE_MANAGER else "Guest")
    )
    return render(
        request,
        "403.html",
        {"user_role_label": role_label, "role": role},
        status=403,
    )
