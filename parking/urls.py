"""URL routes for the parking app."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.home_view, name="home"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("attendant/", views.attendant_dashboard_view, name="attendant_dashboard"),
    path("entry/", views.vehicle_entry_view, name="vehicle_entry"),
    path("exit/", views.vehicle_exit_view, name="vehicle_exit"),
    path("manager/", views.manager_dashboard_view, name="manager_dashboard"),
]
