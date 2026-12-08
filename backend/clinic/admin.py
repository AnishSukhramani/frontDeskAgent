from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.utils.html import format_html

from clinic.db.writer import Actor
from clinic.models import Appointment, AuditLog, CallLog, Handoff, Patient, Provider
from clinic.services.handoffs import close_handoff


def _local(value):
    if value is None:
        return "-"
    return value.astimezone(ZoneInfo(settings.CLINIC_TIMEZONE)).strftime("%Y-%m-%d %H:%M %Z")


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    def save_model(self, request, obj, form, change) -> None:
        raise PermissionDenied("Records change only through clinic.db.writer.write.")

    def delete_model(self, request, obj) -> None:
        raise PermissionDenied("Records change only through clinic.db.writer.write.")


@admin.register(Provider)
class ProviderAdmin(ReadOnlyAdmin):
    list_display = ("name", "specialty", "slot_minutes", "active")
    readonly_fields = ("name", "specialty", "working_hours", "slot_minutes", "active")


@admin.register(Patient)
class PatientAdmin(ReadOnlyAdmin):
    list_display = ("full_name", "date_of_birth", "phone", "created_at")
    search_fields = ("full_name", "phone")
    readonly_fields = ("full_name", "date_of_birth", "phone", "created_at")


@admin.register(Appointment)
class AppointmentAdmin(ReadOnlyAdmin):
    list_display = ("patient", "provider", "start_local", "status", "reason")
    list_filter = ("status", "provider")
    date_hierarchy = "start"
    readonly_fields = (
        "patient",
        "provider",
        "start",
        "end",
        "start_local",
        "end_local",
        "reason",
        "status",
        "rescheduled_from",
        "created_at",
        "updated_at",
    )

    @admin.display(description="Start (clinic time)")
    def start_local(self, obj: Appointment) -> str:
        return _local(obj.start)

    @admin.display(description="End (clinic time)")
    def end_local(self, obj: Appointment) -> str:
        return _local(obj.end)


@admin.register(CallLog)
class CallLogAdmin(ReadOnlyAdmin):
    list_display = ("session_id", "outcome", "started_at", "ended_at", "patient", "langfuse_trace")
    readonly_fields = (
        "session_id",
        "started_at",
        "ended_at",
        "outcome",
        "summary",
        "patient",
        "langfuse_trace",
        "langfuse_trace_id",
    )

    @admin.display(description="Langfuse trace")
    def langfuse_trace(self, obj: CallLog):
        if not obj.langfuse_trace_id:
            return "-"
        host = settings.LANGFUSE_HOST.rstrip("/")
        url = f"{host}/trace/{obj.langfuse_trace_id}"
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>',
            url,
            obj.langfuse_trace_id,
        )


@admin.register(Handoff)
class HandoffAdmin(ReadOnlyAdmin):
    list_display = ("id", "call", "reason", "callback_number", "status", "created_at")
    list_filter = ("status",)
    actions = ("close_handoffs",)
    readonly_fields = ("call", "reason", "callback_number", "status", "created_at")

    def has_change_permission(self, request, obj=None) -> bool:
        return True

    @admin.action(description="Close selected handoffs")
    def close_handoffs(self, request, queryset) -> None:
        closed = 0
        for handoff in queryset:
            if handoff.status != "open":
                continue
            close_handoff(handoff_id=handoff.id, actor=Actor.ADMIN)
            closed += 1
        self.message_user(request, f"Closed {closed} handoff(s).")


@admin.register(AuditLog)
class AuditLogAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "action", "model", "record_id", "actor")
    list_filter = ("action", "actor", "model")
    readonly_fields = ("action", "model", "record_id", "actor", "payload", "created_at")
