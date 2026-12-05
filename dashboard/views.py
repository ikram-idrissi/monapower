from django.contrib.auth.decorators import login_required
from finance.models import ChiffreAffaire
from projects.models import Project, Tender
from finance.models import Decompte, Expense
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from decimal import Decimal
import logging
from datetime import date
from .models import Notification
from .forms import NotificationForm
from .services import generer_notifications
from .services import generer_alertes_dashboard
from .services import generer_alertes_decomptes
from .services import generer_alertes_budget
from .forms import SuiviProjetForm, SuiviTenderForm
from dashboard.services import (
    generer_alertes_dashboard,
    generer_alertes_decomptes,
    generer_alertes_cautions,
)
from dashboard.function_client import calculate, CalculationServiceError

logger = logging.getLogger(__name__)


def _function_decimal(value):
    return Decimal(str(value)) if value is not None else None


@login_required
def dashboard_general(request):
    alertes = generer_alertes_dashboard()

    alertes += generer_alertes_decomptes()

    alertes += generer_alertes_budget()

    alertes += generer_alertes_cautions()

    # ==========================
    # Chiffre d'affaires
    # ==========================

    monapower = ChiffreAffaire.objects.filter(
        entreprise="MONAPOWER"
    ).order_by("annee")

    mourad = ChiffreAffaire.objects.filter(
        entreprise="MOURAD"
    ).order_by("annee")

    annees_monapower = [c.annee for c in monapower]
    ca_monapower = [float(c.montant) for c in monapower]

    annees_mourad = [c.annee for c in mourad]
    ca_mourad = [float(c.montant) for c in mourad]

    today = date.today()
    calculation_payload = {
        'today': today.isoformat(),
        'unread_notifications': Notification.objects.filter(is_read=False).count(),
        'projects': [
            {
                'id': row['id'], 'budget': str(row['montant_marche']),
                'progress': str(row['avancement']) if row['avancement'] is not None else None,
                'status': row['statut'],
                'end_date': row['date_reception_provisoire'].isoformat()
                if row['date_reception_provisoire'] else None,
            }
            for row in Project.objects.values(
                'id', 'montant_marche', 'avancement', 'statut', 'date_reception_provisoire'
            )
        ],
        'tenders': [
            {'status': row['statut']} for row in Tender.objects.values('statut')
        ],
        'expenses': [
            {
                'project_id': row['project_id'], 'amount': str(row['montant']),
                'date': row['date_depense'].isoformat() if row['date_depense'] else None,
            }
            for row in Expense.objects.values('project_id', 'montant', 'date_depense')
        ],
        'decomptes': [
            {
                'project_id': row['project_id'], 'number': row['numero'],
                'cumulative': str(row['montant_cumule']),
            }
            for row in Decompte.objects.values('project_id', 'numero', 'montant_cumule')
        ],
    }
    try:
        metrics = calculate('dashboard', calculation_payload)
    except CalculationServiceError:
        logger.exception('Dashboard calculation service unavailable.')
        return HttpResponse('Les calculs du tableau de bord sont temporairement indisponibles.', status=503)

    for key in ('total_budget', 'total_expense_amount', 'budget_expense_variance', 'total_billed', 'average_progress'):
        metrics[key] = _function_decimal(metrics.get(key))

    context = {
        **metrics,
        'has_demo_data': Project.objects.filter(reference__startswith='DEMO-MP26').exists(),
        'projects': Project.objects.all().order_by('-date_commencement'),
        'alertes': alertes,
        'annees_monapower': annees_monapower,
        'ca_monapower': ca_monapower,

        'annees_mourad': annees_mourad,
        'ca_mourad': ca_mourad,
    }
    return render(
        request,
        'dashboard/dashboard_general.html',
        context
    )

@login_required
def notification_list(request):

    generer_notifications()

    # Marquer toutes les notifications non lues comme lues
    Notification.objects.filter(is_read=False).update(is_read=True)

    notifications = Notification.objects.order_by(
        '-date_echeance',
        '-created_at'
    )

    return render(
        request,
        'dashboard/notification_list.html',
        {
            'notifications': notifications
        }
    )

@login_required
def notification_add(request):
    if request.method == 'POST':
        form = NotificationForm(request.POST)

        if form.is_valid():
            notification = form.save(commit=False)
            notification.is_read = False
            notification.save()

            return redirect('notification_list')

    else:
        form = NotificationForm()

    return render(
        request,
        'dashboard/notification_form.html',
        {'form': form}
    )

@login_required
def notification_edit(request, pk):
    notification = get_object_or_404(Notification, pk=pk)
    if request.method == 'POST':
        form = NotificationForm(request.POST, instance=notification)
        if form.is_valid():
            form.save()
            return redirect('notification_list')
    else:
        form = NotificationForm(instance=notification)
    return render(request, 'dashboard/notification_form.html', {'form': form})


@login_required
def notification_delete(request, pk):
    notification = get_object_or_404(Notification, pk=pk)

    if request.method == 'POST':
        notification.delete()
        return redirect('notification_list')

    return render(
        request,
        'dashboard/notification_confirm_delete.html',
        {'notification': notification}
    )
@login_required
def project_dashboard(request, pk):

    project = get_object_or_404(Project, pk=pk)
    tender = project.tender

    if request.method == "POST":

        projet_form = SuiviProjetForm(
            request.POST,
            instance=project
        )

        tender_form = SuiviTenderForm(
            request.POST,
            instance=tender
        )

        if projet_form.is_valid():
            projet_form.save()

        if tender and tender_form.is_valid():
            tender_form.save()

    else:

        projet_form = SuiviProjetForm(instance=project)

        if tender:
            tender_form = SuiviTenderForm(instance=tender)
        else:
            tender_form = None

    expense_rows = list(project.expenses.values('montant', 'categorie', 'categorie_personnalisee'))
    statement_rows = list(project.decomptes.values(
        'numero', 'montant_cumule', 'revision_prix', 'penalite_retard'
    ))
    calculation_payload = {
        'budget': str(project.montant_marche),
        'expenses': [
            {
                'amount': str(row['montant']),
                'category': row['categorie_personnalisee'] or row['categorie'],
            }
            for row in expense_rows
        ],
        'decomptes': [
            {
                'number': row['numero'], 'cumulative': str(row['montant_cumule']),
                'revision': str(row['revision_prix']), 'penalty': str(row['penalite_retard']),
            }
            for row in statement_rows
        ],
    }
    try:
        metrics = calculate('project', calculation_payload)
    except CalculationServiceError:
        logger.exception('Project calculation service unavailable; project_id=%s', project.pk)
        return HttpResponse('Les indicateurs financiers sont temporairement indisponibles.', status=503)

    for key in ('montant_marche', 'total_depenses', 'total_decomptes', 'revision_prix',
                'penalite_retard', 'montant_execute', 'marge', 'budget_restant'):
        metrics[key] = _function_decimal(metrics.get(key))
    

    context = {
        'project': project,
        **metrics,
        'projet_form': projet_form,
        'tender_form': tender_form,

    }

    return render(
        request,
        'dashboard/project_dashboard.html',
        context
    )
