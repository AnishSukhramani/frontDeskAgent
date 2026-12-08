from rest_framework import serializers

from clinic.models import CallOutcome


class VerifyPatientSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=200)
    date_of_birth = serializers.DateField()


class CreatePatientSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=200)
    date_of_birth = serializers.DateField()
    phone = serializers.CharField(max_length=32)


class BookSerializer(serializers.Serializer):
    patient_id = serializers.IntegerField()
    provider_id = serializers.IntegerField()
    start = serializers.DateTimeField()
    reason = serializers.CharField(max_length=500, allow_blank=True, required=False, default="")


class RescheduleSerializer(serializers.Serializer):
    patient_id = serializers.IntegerField()
    new_start = serializers.DateTimeField()


class CancelSerializer(serializers.Serializer):
    patient_id = serializers.IntegerField()


class HandoffSerializer(serializers.Serializer):
    session_id = serializers.CharField(max_length=255)
    reason = serializers.CharField(max_length=500)
    callback_number = serializers.CharField(max_length=32)


class StartCallSerializer(serializers.Serializer):
    session_id = serializers.CharField(max_length=255)
    langfuse_trace_id = serializers.CharField(max_length=64, allow_blank=True, required=False, default="")


class EndCallSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=CallOutcome.choices)
    summary = serializers.CharField(allow_blank=True, required=False, default="")
    patient_id = serializers.IntegerField(required=False, allow_null=True)
    langfuse_trace_id = serializers.CharField(max_length=64, allow_blank=True, required=False, default="")
