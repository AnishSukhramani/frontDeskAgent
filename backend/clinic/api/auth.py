import hmac

from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, ParseError, ValidationError
from rest_framework.response import Response


class ServicePrincipal:
    is_authenticated = True
    is_anonymous = False
    pk = None

    def __str__(self) -> str:
        return "clinic-api"


def tokens_match(provided: str, expected: str) -> bool:
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


class BearerTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        header = request.META.get("HTTP_AUTHORIZATION", "")
        if not header.startswith("Bearer "):
            raise AuthenticationFailed("Missing bearer token.")
        provided = header[7:]
        if not provided or not tokens_match(provided, settings.CLINIC_API_TOKEN):
            raise AuthenticationFailed("Invalid bearer token.")
        return (ServicePrincipal(), None)


def exception_handler(exc, context):
    from rest_framework.views import exception_handler as drf_exception_handler

    if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
        return Response(
            {"error": "unauthorized", "message": "A valid bearer token is required."},
            status=401,
        )
    if isinstance(exc, (ValidationError, ParseError)):
        return Response(
            {"error": "invalid_input", "message": "The request was missing a required field or had a bad value."},
            status=400,
        )
    return drf_exception_handler(exc, context)
