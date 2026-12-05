"""Authenticated HTTP client for the MONAPOWER calculation Azure Functions."""
import json
import logging
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from django.conf import settings

logger = logging.getLogger(__name__)


class CalculationServiceError(RuntimeError):
    """The remote calculation function could not return a usable result."""


def calculate(function_name, payload):
    base_url = os.environ.get("MONAPOWER_CALCULATIONS_URL", "").strip().rstrip("/")
    function_key = os.environ.get("MONAPOWER_CALCULATIONS_KEY", "").strip()
    if function_name not in {"dashboard", "project"}:
        raise CalculationServiceError("Unknown calculation service.")
    if not base_url or not function_key:
        if settings.DEBUG:
            from dashboard.calculation_engine import dashboard_metrics, project_metrics
            local = dashboard_metrics if function_name == "dashboard" else project_metrics
            return local(payload)
        raise CalculationServiceError("Calculation service is not configured.")

    # FunctionApp routes in function_app.py are
    # /api/monapower/calculations/{dashboard|project}. Accept either the app
    # root or that shared route prefix as MONAPOWER_CALCULATIONS_URL.
    route_prefix = os.environ.get(
        "MONAPOWER_CALCULATIONS_ROUTE_PREFIX",
        "api/monapower/calculations",
    ).strip("/")
    configured_path = urlsplit(base_url).path.rstrip("/")
    expected_suffix = f"/{route_prefix}"
    endpoint_base = (
        base_url
        if configured_path.endswith(expected_suffix)
        else f"{base_url}/{route_prefix}"
    )
    url = f"{endpoint_base}/{function_name}"
    request = Request(
        url,
        data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-functions-key": function_key},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
        if not isinstance(result, dict):
            raise ValueError("Function response must be a JSON object.")
        logger.info("Azure calculation completed; function=%s", function_name)
        return result
    except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        logger.error(
            "Azure calculation failed; function=%s error_type=%s status=%s",
            function_name, type(exc).__name__, getattr(exc, "code", "n/a"),
        )
        raise CalculationServiceError("Azure calculation could not be completed.") from None
