"""
Couche de services pour la génération automatique des notifications.

Ce module ne modifie ni les modèles, ni les vues, ni les formulaires.
Il est conçu pour être exécuté une fois par jour (via la management
command `generer_notifications`, planifiée à 12h00).

Mécanisme de rattrapage : une notification est créée si sa date de
déclenchement est aujourd'hui OU déjà passée (le programme peut ne pas
tourner certains jours si le PC est éteint). Elle n'est en revanche
jamais créée à l'avance. L'anti-doublon empêche qu'un rattrapage ne
recrée une notification déjà émise au bon moment.

Anti-doublon : comme Notification n'a aucune contrainte d'unicité en base
(décision volontaire, voir dashboard/models.py), chaque fonction vérifie
manuellement l'existence d'une notification identique avant toute création,
via Notification.objects.filter(...).exists().
"""

from datetime import timedelta
from django.utils import timezone

from projects.models import Project, Tender
from finance.models import Decompte
from dashboard.models import Notification
from datetime import date
from projects.models import Project


def _notification_existe(type_notification, date_echeance, project=None, decompte=None, tender=None):
    """
    Vérifie si une notification identique existe déjà.
    Une notification est considérée comme un doublon si type_notification,
    date_echeance, project, decompte et tender correspondent tous.
    """
    return Notification.objects.filter(
        type_notification=type_notification,
        date_echeance=date_echeance,
        project=project,
        decompte=decompte,
        tender=tender,
    ).exists()


def generer_notifications_decomptes():
    """
    Crée la notification 'facture_decompte' pour un décompte dès que
    J-3 avant sa date_fin est atteint ou dépassé (rattrapage inclus),
    jamais à l'avance.
    """
    aujourd_hui = timezone.now().date()

    for decompte in Decompte.objects.all():
        if not decompte.date_fin:
            continue

        date_declenchement = decompte.date_fin - timedelta(days=3)

        # Pas encore atteint : on attend, pas de création à l'avance.
        if date_declenchement > aujourd_hui:
            continue

        if not _notification_existe(
            type_notification='facture_decompte',
            date_echeance=date_declenchement,
            decompte=decompte,
        ):
            Notification.objects.create(
                type_notification='facture_decompte',
                message=(
                    f"Préparer la facture du décompte n°{decompte.numero} "
                    f"du projet {decompte.project.reference} "
                    f"(échéance le {decompte.date_fin})."
                ),
                date_echeance=date_declenchement,
                decompte=decompte,
            )


def generer_notifications_receptions():
    """
    Crée les notifications J-30 et J-3 pour la réception provisoire et la
    réception définitive de chaque projet, dès que l'échéance est atteinte
    ou dépassée (rattrapage inclus), jamais à l'avance.

    Optimisation : si la réception correspondante a déjà été actée
    manuellement (reception_provisoire_effectuee / reception_definitive_effectuee
    = True), on ne traite plus ses notifications — inutile de continuer à
    rappeler un événement déjà survenu.
    """
    aujourd_hui = timezone.now().date()

    for project in Project.objects.all():

        # --- Réception provisoire ---
        if project.date_reception_provisoire and not project.reception_provisoire_effectuee:
            echeances_provisoire = [
                ('reception_provisoire_1mois', project.date_reception_provisoire - timedelta(days=30)),
                ('reception_provisoire_3jours', project.date_reception_provisoire - timedelta(days=3)),
            ]
            for type_notif, date_declenchement in echeances_provisoire:
                if date_declenchement > aujourd_hui:
                    continue

                if not _notification_existe(
                    type_notification=type_notif,
                    date_echeance=date_declenchement,
                    project=project,
                ):
                    Notification.objects.create(
                        type_notification=type_notif,
                        message=(
                            f"Réception provisoire du projet {project.reference} "
                            f"prévue le {project.date_reception_provisoire}."
                        ),
                        date_echeance=date_declenchement,
                        project=project,
                    )

        # --- Réception définitive ---
        if project.date_reception_definitive and not project.reception_definitive_effectuee:
            echeances_definitive = [
                ('reception_definitive_1mois', project.date_reception_definitive - timedelta(days=30)),
                ('reception_definitive_3jours', project.date_reception_definitive - timedelta(days=3)),
            ]
            for type_notif, date_declenchement in echeances_definitive:
                if date_declenchement > aujourd_hui:
                    continue

                if not _notification_existe(
                    type_notification=type_notif,
                    date_echeance=date_declenchement,
                    project=project,
                ):
                    Notification.objects.create(
                        type_notification=type_notif,
                        message=(
                            f"Réception définitive du projet {project.reference} "
                            f"prévue le {project.date_reception_definitive}."
                        ),
                        date_echeance=date_declenchement,
                        project=project,
                    )


def generer_notifications_cautions():
    """
    Crée les notifications liées au cycle de caution d'un appel d'offres,
    selon son statut. Chaque notification n'est créée qu'une seule fois
    par appel d'offres, jamais répétée à chaque exécution.

    Logique inchangée : ce cycle dépend d'un statut, pas d'une date
    future, donc aucune notion de rattrapage n'est nécessaire ici.

    Règles :
    - statut == 'refuse'
        -> notification "remboursement_caution_provisoire"
    - statut == 'accepte' ET caution_definitive_preparee == False
        -> notification "preparation_caution_definitive"
    - caution_definitive_preparee == True
        -> notification "remboursement_caution_provisoire"
        -> (et on ne crée plus "preparation_caution_definitive")
    """
    aujourd_hui = timezone.now().date()

    for tender in Tender.objects.all():
        if tender.statut == 'refuse':
            if not Notification.objects.filter(
                type_notification='remboursement_caution_provisoire',
                tender=tender,
            ).exists():
                Notification.objects.create(
                    type_notification='remboursement_caution_provisoire',
                    message=(
                        f"Appel d'offres {tender.reference} refusé : "
                        f"demander le remboursement de la caution provisoire."
                    ),
                    date_echeance=aujourd_hui,
                    tender=tender,
                )

        elif tender.statut == 'accepte':

            # Préparer la caution définitive
            if not tender.caution_definitive_preparee:
                if not Notification.objects.filter(
                    type_notification='preparation_caution_definitive',
                    tender=tender,
                ).exists():

                    Notification.objects.create(
                        type_notification='preparation_caution_definitive',
                        message=(
                            f"Appel d'offres {tender.reference} accepté : "
                            f"préparer la caution définitive."
                        ),
                        date_echeance=aujourd_hui,
                        tender=tender,
                    )

            # Après préparation de la caution définitive
            elif not tender.caution_provisoire_recuperee:

                if not Notification.objects.filter(
                    type_notification='remboursement_caution_provisoire',
                    tender=tender,
                ).exists():

                    Notification.objects.create(
                        type_notification='remboursement_caution_provisoire',
                        message=(
                            f"Caution définitive préparée pour l'appel d'offres "
                            f"{tender.reference} : demander le remboursement "
                            f"de la caution provisoire."
                        ),
                        date_echeance=aujourd_hui,
                        tender=tender,
                    )

def generer_notifications():
    """
    Point d'entrée unique : exécute les trois générateurs ci-dessus.
    Conçu pour être appelé une fois par jour par la management command
    `generer_notifications` (planifiée à 12h00 via le planificateur
    de tâches du système).
    """
    generer_notifications_decomptes()
    generer_notifications_receptions()
    generer_notifications_cautions()


def generer_alertes_dashboard():

    alertes = []

    aujourd_hui = date.today()

    for project in Project.objects.all():

        # Vérifier que la date existe
        if project.date_reception_provisoire and not project.reception_provisoire_effectuee:

            jours = (
                project.date_reception_provisoire - aujourd_hui
            ).days

            if 0 <= jours <= 30:

                alertes.append({
                    'type': 'warning',
                    'message': (
                        f"Le projet {project.reference} "
                        f"a une réception provisoire dans {jours} jours."
                    ),
                    'project': project
                })
        # Vérifier la réception définitive
        if project.date_reception_definitive and not project.reception_definitive_effectuee:

            jours = (
                project.date_reception_definitive - aujourd_hui
            ).days

            if 0 <= jours <= 30:

                alertes.append({
                    'type': 'danger',
                    'message': (
                        f"Le projet {project.reference} "
                        f"a une réception définitive dans {jours} jours."
                    ),
                    'project': project
                })
            
    return alertes

from projects.models import Project
from datetime import date
import calendar


def generer_alertes_decomptes():

    alertes = []

    aujourd_hui = date.today()

    for project in Project.objects.all():

        if not project.date_commencement:
            continue

        # Calcul des dates de fin des décomptes
        date_debut = project.date_commencement

        for numero in range(1, project.nombre_decomptes + 1):
            # Vérifier si ce décompte existe déjà
            if Decompte.objects.filter(
                project=project,
                numero=numero
            ).exists():
                continue

            mois = numero * project.duree_decompte_mois

            month = date_debut.month - 1 + mois
            year = date_debut.year + month // 12
            month = month % 12 + 1
            day = min(
                date_debut.day,
                calendar.monthrange(year, month)[1]
            )

            date_fin = date_debut.replace(
                year=year,
                month=month,
                day=day
            )

            jours = (date_fin - aujourd_hui).days

            if 0 <= jours <= 3:

                alertes.append({
                    'type': 'info',
                    'message': (
                        f"Préparer le décompte n°{numero} "
                        f"du projet {project.reference} "
                        f"(fin prévue le {date_fin})"
                    ),
                    'project': project
                })

    return alertes
def generer_alertes_cautions():

    alertes = []

    for tender in Tender.objects.all():

        projet = tender.projects.first()

        if tender.statut == "accepte" and not tender.caution_definitive_preparee:

            alertes.append({
                "type": "warning",
                "message": (
                    f"Préparer la caution définitive de l'appel d'offres "
                    f"{tender.reference}"
                    f"{' (Projet : ' + projet.reference + ')' if projet else ''}."
                ),
                "tender": tender,
            })

        elif (
            tender.statut == "accepte"
            and tender.caution_definitive_preparee
            and not tender.caution_provisoire_recuperee
        ):

            alertes.append({
                "type": "info",
                "message": (
                    f"Récupérer la caution provisoire de l'appel d'offres "
                    f"{tender.reference}"
                    f"{' (Projet : ' + projet.reference + ')' if projet else ''}."
                ),
                "tender": tender,
            })

        elif (
            tender.statut == "refuse"
            and not tender.caution_provisoire_recuperee
        ):

            alertes.append({
                "type": "danger",
                "message": (
                    f"Récupérer la caution provisoire de l'appel d'offres "
                    f"{tender.reference}"
                    f"{' (Projet : ' + projet.reference + ')' if projet else ''}"
                    f" (refusé)."
                ),
                "tender": tender,
            })

    return alertes

def generer_alertes_budget():

    alertes = []

    for project in Project.objects.all():

        # Le projet est terminé : plus besoin d'afficher d'alerte budget
        if project.statut == "termine":
            continue

        if project.montant_marche <= 0:
            continue

        total_depenses = sum(
            depense.montant
            for depense in project.expenses.all()
        )

        pourcentage = (
            total_depenses / project.montant_marche
        ) * 100

        if pourcentage >= 100:

            alertes.append({
                'type': 'danger',
                'message': (
                    f"Le projet {project.reference} a dépassé son budget "
                    f"({pourcentage:.2f} % consommé)."
                ),
                'project': project
            })

        elif pourcentage >= 70:

            alertes.append({
                'type': 'warning',
                'message': (
                    f"Le projet {project.reference} a consommé "
                    f"{pourcentage:.2f} % de son budget."
                ),
                'project': project
            })

    return alertes
