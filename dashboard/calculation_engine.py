"""Pure calculation routines executed by the MONAPOWER Azure Function."""
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation


def _decimal(value, field):
    try:
        return Decimal(str(value if value is not None else "0"))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Invalid numeric value for {field}.") from None


def _date(value, field):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)) if value else None
    except (TypeError, ValueError):
        raise ValueError(f"Invalid date value for {field}.") from None


def _month_offset(month, offset):
    index = month.year * 12 + month.month - 1 + offset
    return date(index // 12, index % 12 + 1, 1)


def dashboard_metrics(payload):
    """Reproduce the dashboard aggregates from Django-provided DB records."""
    projects = payload.get("projects", [])
    tenders = payload.get("tenders", [])
    expenses = payload.get("expenses", [])
    statements = payload.get("decomptes", [])
    today = _date(payload.get("today"), "today") or date.today()

    if not all(isinstance(rows, list) for rows in (projects, tenders, expenses, statements)):
        raise ValueError("Calculation records must be arrays.")

    project_by_id = {str(row["id"]): row for row in projects}
    project_status = defaultdict(int)
    total_budget = Decimal("0")
    progress_values = []
    overdue = 0
    for project in projects:
        total_budget += _decimal(project.get("budget"), "budget")
        project_status[str(project.get("status", ""))] += 1
        progress = project.get("progress")
        if progress is not None:
            progress_values.append(_decimal(progress, "progress"))
        end_date = _date(project.get("end_date"), "end_date")
        if project.get("status") == "en_cours" and end_date and end_date < today:
            overdue += 1

    tender_status = defaultdict(int)
    for tender in tenders:
        tender_status[str(tender.get("status", ""))] += 1

    total_expenses = Decimal("0")
    monthly_expenses = defaultdict(lambda: Decimal("0"))
    for expense in expenses:
        amount = _decimal(expense.get("amount"), "expense amount")
        total_expenses += amount
        expense_date = _date(expense.get("date"), "expense date")
        if expense_date:
            monthly_expenses[expense_date.strftime("%Y-%m")] += amount

    latest_by_project = {}
    for statement in statements:
        project_id = str(statement.get("project_id"))
        if project_id not in project_by_id:
            continue
        number = int(statement.get("number") or 0)
        if project_id not in latest_by_project or number > latest_by_project[project_id][0]:
            latest_by_project[project_id] = (
                number, _decimal(statement.get("cumulative"), "cumulative amount")
            )
    total_billed = sum((row[1] for row in latest_by_project.values()), Decimal("0"))

    month_starts = [_month_offset(today.replace(day=1), offset) for offset in range(-5, 1)]
    average_progress = (
        sum(progress_values, Decimal("0")) / len(progress_values)
        if progress_values else None
    )
    return {
        "total_projects": len(projects),
        "total_tenders": len(tenders),
        "total_decomptes": len(statements),
        "total_expenses": len(expenses),
        "notifications_non_lues": int(payload.get("unread_notifications", 0)),
        "projects_in_progress": project_status.get("en_cours", 0),
        "projects_completed": project_status.get("termine", 0),
        "projects_overdue": overdue,
        "total_budget": str(total_budget),
        "total_expense_amount": str(total_expenses),
        "budget_expense_variance": str(total_budget - total_expenses),
        "total_billed": str(total_billed),
        "average_progress": str(average_progress) if average_progress is not None else None,
        "pending_tenders": tender_status.get("en_attente", 0),
        "project_status_labels": ["En cours", "Terminés"],
        "project_status_values": [project_status.get("en_cours", 0), project_status.get("termine", 0)],
        "tender_status_labels": ["En attente", "Acceptés", "Refusés"],
        "tender_status_values": [tender_status.get("en_attente", 0), tender_status.get("accepte", 0), tender_status.get("refuse", 0)],
        "monthly_expense_labels": [month.strftime("%b %Y") for month in month_starts],
        "monthly_expense_values": [float(monthly_expenses.get(month.strftime("%Y-%m"), 0)) for month in month_starts],
    }


def project_metrics(payload):
    """Preserve the formulas currently shown by the project dashboard."""
    budget = _decimal(payload.get("budget"), "budget")
    expenses = payload.get("expenses", [])
    statements = payload.get("decomptes", [])
    total_expenses = sum(
        (_decimal(row.get("amount"), "expense amount") for row in expenses),
        Decimal("0"),
    )
    latest = max(statements, key=lambda row: int(row.get("number") or 0), default=None)
    cumulative = _decimal(latest.get("cumulative"), "cumulative amount") if latest else Decimal("0")
    revision = _decimal(latest.get("revision"), "price revision") if latest else Decimal("0")
    penalty = _decimal(latest.get("penalty"), "late penalty") if latest else Decimal("0")
    executed = cumulative + revision - penalty
    margin = executed - total_expenses
    remaining = budget - executed
    expense_ratio = (total_expenses / executed * Decimal("100")) if executed > 0 else Decimal("0")
    market_ratio = (executed / budget * Decimal("100")) if budget > 0 else Decimal("0")
    by_category = defaultdict(float)
    for row in expenses:
        category = str(row.get("category") or "")
        if category:
            by_category[category] += float(_decimal(row.get("amount"), "expense amount"))
    return {
        "montant_marche": str(budget),
        "total_depenses": str(total_expenses),
        "total_decomptes": str(cumulative),
        "revision_prix": str(revision),
        "penalite_retard": str(penalty),
        "montant_execute": str(executed),
        "marge": str(margin),
        "budget_restant": str(remaining),
        "pourcentage_depenses": round(float(expense_ratio), 2),
        "pourcentage_marche": round(float(market_ratio), 2),
        "etat_projet": "rentable" if margin > 0 else "equilibre" if margin == 0 else "deficitaire",
        "categories": list(by_category),
        "montants": list(by_category.values()),
    }
