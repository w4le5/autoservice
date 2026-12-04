"""Unified API error format: {"code": "...", "detail": "..."}."""
from rest_framework import exceptions
from rest_framework.views import exception_handler

STATUS_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    406: "not_acceptable",
    409: "conflict",
    415: "unsupported_media_type",
    429: "throttled",
}


def api_exception_handler(exc, context):
    """Wrap DRF's default handler and normalize the response body.

    Validation errors keep field-level messages under the extra ``errors`` key.
    """
    response = exception_handler(exc, context)
    if response is None:
        return None

    status_code = response.status_code
    fallback_code = STATUS_CODES.get(status_code, "error")

    if isinstance(exc, exceptions.ValidationError):
        response.data = {
            "code": "validation_error",
            "detail": "Invalid input.",
            "errors": response.data,
        }
        return response

    code = fallback_code
    if isinstance(exc, exceptions.APIException):
        exc_code = exc.get_codes()
        if isinstance(exc_code, str):
            code = exc_code

    data = response.data
    if isinstance(data, dict) and "detail" in data:
        detail = data["detail"]
    else:
        detail = data
    if not isinstance(detail, str):
        detail = str(detail)

    response.data = {"code": code, "detail": detail}
    return response
