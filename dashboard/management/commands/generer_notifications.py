"""
Management command Django : génération automatique des notifications.

Usage :
    py manage.py generer_notifications

Conçue pour être exécutée une fois par jour (planification système, ex.
Planificateur de tâches Windows à 12h00). Elle ne fait qu'appeler la
fonction generer_notifications() de dashboard/services.py, qui contient
toute la logique métier — cette commande n'a aucune règle métier propre.
"""

from django.core.management.base import BaseCommand
from dashboard.services import generer_notifications


class Command(BaseCommand):
    help = "Génère automatiquement les notifications (décomptes, réceptions, cautions)."

    def handle(self, *args, **options):
        generer_notifications()
        self.stdout.write(
            self.style.SUCCESS("Notifications générées avec succès.")
        )