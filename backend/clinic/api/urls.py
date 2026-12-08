from django.urls import path

from clinic.api.views import (
    AvailabilityView,
    BookView,
    CancelView,
    CreatePatientView,
    EndCallView,
    HandoffView,
    HealthView,
    PatientAppointmentsView,
    RescheduleView,
    StartCallView,
    VerifyPatientView,
)

urlpatterns = [
    path("health", HealthView.as_view()),
    path("patients/verify", VerifyPatientView.as_view()),
    path("patients", CreatePatientView.as_view()),
    path("patients/<int:patient_id>/appointments", PatientAppointmentsView.as_view()),
    path("availability", AvailabilityView.as_view()),
    path("appointments", BookView.as_view()),
    path("appointments/<int:appointment_id>/reschedule", RescheduleView.as_view()),
    path("appointments/<int:appointment_id>/cancel", CancelView.as_view()),
    path("handoffs", HandoffView.as_view()),
    path("calls/start", StartCallView.as_view()),
    path("calls/<str:session_id>/end", EndCallView.as_view()),
]
