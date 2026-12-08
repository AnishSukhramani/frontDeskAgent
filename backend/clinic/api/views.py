from datetime import date

from rest_framework.response import Response
from rest_framework.views import APIView

from clinic.db.writer import Actor
from clinic.errors import ClinicError
from clinic.services.calls import call_payload, end_call, start_call
from clinic.services.handoffs import create_handoff, handoff_payload
from clinic.services.patients import create_patient, patient_payload, verify_patient
from clinic.services.scheduling import (
    appointment_payload,
    book_appointment,
    cancel_appointment,
    open_slots,
    reschedule_appointment,
    upcoming_appointments,
)


class ClinicAPIView(APIView):
    def respond(self, action, *, status: int = 200):
        try:
            body = action()
        except ClinicError as exc:
            return Response({"error": exc.code, "message": exc.message}, status=exc.status)
        return Response(body, status=status)

    def validated(self, serializer_cls):
        serializer = serializer_cls(data=self.request.data)
        if not serializer.is_valid():
            raise ClinicError(
                "invalid_input",
                "The request was missing a required field or had a bad value.",
            )
        return serializer.validated_data


class HealthView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        return Response({"status": "ok"})


class VerifyPatientView(ClinicAPIView):
    def post(self, request):
        from clinic.api.serializers import VerifyPatientSerializer

        def action():
            data = self.validated(VerifyPatientSerializer)
            patient = verify_patient(full_name=data["full_name"], date_of_birth=data["date_of_birth"])
            return {"patient": patient_payload(patient)}

        return self.respond(action)


class CreatePatientView(ClinicAPIView):
    def post(self, request):
        from clinic.api.serializers import CreatePatientSerializer

        def action():
            data = self.validated(CreatePatientSerializer)
            patient = create_patient(
                full_name=data["full_name"],
                date_of_birth=data["date_of_birth"],
                phone=data["phone"],
                actor=Actor.AGENT,
            )
            return {"patient": patient_payload(patient)}

        return self.respond(action, status=201)


class AvailabilityView(ClinicAPIView):
    def get(self, request):
        def action():
            provider_id = _optional_int(request.query_params.get("provider_id"), "provider_id")
            date_from = _required_date(request.query_params.get("date_from"), "date_from")
            date_to = _required_date(request.query_params.get("date_to"), "date_to")
            slots = open_slots(
                provider_id=provider_id,
                provider_name=request.query_params.get("provider") or None,
                specialty=request.query_params.get("specialty") or None,
                date_from=date_from,
                date_to=date_to,
            )
            return {"slots": slots}

        return self.respond(action)


class PatientAppointmentsView(ClinicAPIView):
    def get(self, request, patient_id: int):
        def action():
            return {"appointments": upcoming_appointments(patient_id=patient_id)}

        return self.respond(action)


class BookView(ClinicAPIView):
    def post(self, request):
        from clinic.api.serializers import BookSerializer

        def action():
            data = self.validated(BookSerializer)
            appointment = book_appointment(
                patient_id=data["patient_id"],
                provider_id=data["provider_id"],
                start=data["start"],
                reason=data.get("reason") or "",
                actor=Actor.AGENT,
            )
            return {"appointment": appointment_payload(appointment)}

        return self.respond(action, status=201)


class RescheduleView(ClinicAPIView):
    def post(self, request, appointment_id: int):
        from clinic.api.serializers import RescheduleSerializer

        def action():
            data = self.validated(RescheduleSerializer)
            appointment = reschedule_appointment(
                appointment_id=appointment_id,
                patient_id=data["patient_id"],
                new_start=data["new_start"],
                actor=Actor.AGENT,
            )
            return {"appointment": appointment_payload(appointment)}

        return self.respond(action)


class CancelView(ClinicAPIView):
    def post(self, request, appointment_id: int):
        from clinic.api.serializers import CancelSerializer

        def action():
            data = self.validated(CancelSerializer)
            appointment = cancel_appointment(
                appointment_id=appointment_id,
                patient_id=data["patient_id"],
                actor=Actor.AGENT,
            )
            return {"appointment": appointment_payload(appointment)}

        return self.respond(action)


class HandoffView(ClinicAPIView):
    def post(self, request):
        from clinic.api.serializers import HandoffSerializer

        def action():
            data = self.validated(HandoffSerializer)
            handoff = create_handoff(
                session_id=data["session_id"],
                reason=data["reason"],
                callback_number=data["callback_number"],
                actor=Actor.AGENT,
            )
            return {"handoff": handoff_payload(handoff)}

        return self.respond(action, status=201)


class StartCallView(ClinicAPIView):
    def post(self, request):
        from clinic.api.serializers import StartCallSerializer

        def action():
            data = self.validated(StartCallSerializer)
            call = start_call(
                session_id=data["session_id"],
                langfuse_trace_id=data.get("langfuse_trace_id") or "",
                actor=Actor.AGENT,
            )
            return {"call": call_payload(call)}

        return self.respond(action, status=201)


class EndCallView(ClinicAPIView):
    def post(self, request, session_id: str):
        from clinic.api.serializers import EndCallSerializer

        def action():
            data = self.validated(EndCallSerializer)
            call = end_call(
                session_id=session_id,
                outcome=data["outcome"],
                summary=data.get("summary") or "",
                patient_id=data.get("patient_id"),
                langfuse_trace_id=data.get("langfuse_trace_id") or "",
                actor=Actor.AGENT,
            )
            return {"call": call_payload(call)}

        return self.respond(action)


def _optional_int(value: str | None, field: str) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise ClinicError("invalid_input", f"{field} must be a number.") from exc


def _required_date(value: str | None, field: str) -> date:
    if not value:
        raise ClinicError("invalid_input", f"{field} is required.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ClinicError("invalid_input", f"{field} must be YYYY-MM-DD.") from exc
