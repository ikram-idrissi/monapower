import json
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.test import SimpleTestCase
import azure.functions as func

from dashboard.calculation_engine import dashboard_metrics, project_metrics
from dashboard.function_client import calculate
import function_app


class CalculationEngineTests(SimpleTestCase):
    def test_dashboard_calculations_use_project_financial_records(self):
        result = dashboard_metrics({
            "today": "2026-12-03",
            "unread_notifications": 2,
            "projects": [
                {"id": 1, "budget": "1000.00", "progress": "50", "status": "en_cours", "end_date": "2026-12-01"},
                {"id": 2, "budget": "500.00", "progress": "100", "status": "termine", "end_date": "2026-11-01"},
            ],
            "tenders": [{"status": "en_attente"}, {"status": "accepte"}],
            "expenses": [
                {"project_id": 1, "amount": "100.00", "date": "2026-12-01"},
                {"project_id": 1, "amount": "25.50", "date": "2026-11-30"},
            ],
            "decomptes": [
                {"project_id": 1, "number": 1, "cumulative": "200.00"},
                {"project_id": 1, "number": 2, "cumulative": "300.00"},
                {"project_id": 2, "number": 1, "cumulative": "400.00"},
            ],
        })

        self.assertEqual(result["total_projects"], 2)
        self.assertEqual(result["projects_in_progress"], 1)
        self.assertEqual(result["projects_completed"], 1)
        self.assertEqual(result["projects_overdue"], 1)
        self.assertEqual(result["pending_tenders"], 1)
        self.assertEqual(result["notifications_non_lues"], 2)
        self.assertEqual(Decimal(result["total_budget"]), Decimal("1500.00"))
        self.assertEqual(Decimal(result["total_expense_amount"]), Decimal("125.50"))
        self.assertEqual(Decimal(result["budget_expense_variance"]), Decimal("1374.50"))
        self.assertEqual(Decimal(result["total_billed"]), Decimal("700.00"))
        self.assertEqual(Decimal(result["average_progress"]), Decimal("75"))

    def test_project_financial_calculations(self):
        result = project_metrics({
            "budget": "1000.00",
            "expenses": [
                {"amount": "100.00", "category": "Béton"},
                {"amount": "50.00", "category": "Béton"},
                {"amount": "25.00", "category": "Transport"},
            ],
            "decomptes": [
                {"number": 1, "cumulative": "200.00", "revision": "5.00", "penalty": "2.00"},
                {"number": 2, "cumulative": "400.00", "revision": "10.00", "penalty": "4.00"},
            ],
        })

        self.assertEqual(Decimal(result["total_depenses"]), Decimal("175.00"))
        self.assertEqual(Decimal(result["total_decomptes"]), Decimal("400.00"))
        self.assertEqual(Decimal(result["montant_execute"]), Decimal("406.00"))
        self.assertEqual(Decimal(result["marge"]), Decimal("231.00"))
        self.assertEqual(Decimal(result["budget_restant"]), Decimal("594.00"))
        self.assertEqual(result["pourcentage_marche"], 40.6)
        self.assertEqual(result["etat_projet"], "rentable")


class CalculationClientTests(SimpleTestCase):
    @patch.dict("os.environ", {
        "MONAPOWER_CALCULATIONS_URL": "https://example.azurewebsites.net",
        "MONAPOWER_CALCULATIONS_KEY": "test-only-function-key",
    }, clear=False)
    @patch("dashboard.function_client.urlopen")
    def test_client_calls_the_registered_function_route(self, mocked_urlopen):
        mocked_urlopen.return_value.__enter__.return_value = BytesIO(
            json.dumps({"total_projects": 3}).encode("utf-8")
        )

        result = calculate("dashboard", {"projects": []})

        self.assertEqual(result, {"total_projects": 3})
        request = mocked_urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://example.azurewebsites.net/api/monapower/calculations/dashboard",
        )
        self.assertEqual(request.get_header("X-functions-key"), "test-only-function-key")
        self.assertEqual(mocked_urlopen.call_args.kwargs["timeout"], 20)

    @patch.dict("os.environ", {
        "MONAPOWER_CALCULATIONS_URL": "https://example.azurewebsites.net/api/monapower/calculations",
        "MONAPOWER_CALCULATIONS_KEY": "test-only-function-key",
    }, clear=False)
    @patch("dashboard.function_client.urlopen")
    def test_client_accepts_a_preconfigured_route_prefix(self, mocked_urlopen):
        mocked_urlopen.return_value.__enter__.return_value = BytesIO(b'{"ok": true}')

        calculate("project", {"budget": "0"})

        self.assertEqual(
            mocked_urlopen.call_args.args[0].full_url,
            "https://example.azurewebsites.net/api/monapower/calculations/project",
        )


class AzureFunctionHandlerTests(SimpleTestCase):
    def _post(self, handler, payload):
        request = func.HttpRequest(
            method="POST",
            url="http://localhost/api/monapower/calculations/test",
            headers={"Content-Type": "application/json"},
            params={},
            route_params={},
            body=json.dumps(payload).encode("utf-8"),
        )
        response = handler(request)
        return response.status_code, json.loads(response.get_body())

    def test_dashboard_handler_executes_function_calculation(self):
        payload = {
            "today": "2026-12-03",
            "projects": [{"id": 1, "budget": "900.00", "progress": "25", "status": "en_cours"}],
            "tenders": [{"status": "en_attente"}],
            "expenses": [{"project_id": 1, "amount": "125.00", "date": "2026-12-01"}],
            "decomptes": [{"project_id": 1, "number": 1, "cumulative": "200.00"}],
        }

        status, actual = self._post(function_app.calculate_dashboard, payload)

        self.assertEqual(status, 200)
        self.assertEqual(actual, dashboard_metrics(payload))

    def test_project_handler_executes_function_calculation(self):
        payload = {
            "budget": "900.00",
            "expenses": [{"amount": "125.00", "category": "Béton"}],
            "decomptes": [{"number": 1, "cumulative": "200.00", "revision": "5.00", "penalty": "2.00"}],
        }

        status, actual = self._post(function_app.calculate_project, payload)

        self.assertEqual(status, 200)
        self.assertEqual(actual, project_metrics(payload))

    def test_handler_rejects_malformed_payload(self):
        request = func.HttpRequest(
            method="POST", url="http://localhost/", headers={}, params={},
            route_params={}, body=b"not-json",
        )

        response = function_app.calculate_dashboard(request)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(json.loads(response.get_body()), {"error": "Invalid calculation payload."})

    def test_all_five_expected_function_handlers_are_registered(self):
        functions = {
            item.get_function_name(): json.loads(item.get_function_json())
            for item in function_app.app.get_functions()
        }
        self.assertEqual(set(functions), {
            "analyze_decompte_document",
            "analyze_uploaded_document",
            "calculate_dashboard",
            "calculate_project",
            "process_pdf_event",
        })
        for name, route in (
            ("calculate_dashboard", "monapower/calculations/dashboard"),
            ("calculate_project", "monapower/calculations/project"),
        ):
            binding = functions[name]["bindings"][0]
            self.assertEqual(binding["route"], route)
            self.assertEqual(binding["authLevel"], "FUNCTION")
            self.assertEqual(binding["methods"], ["POST"])
