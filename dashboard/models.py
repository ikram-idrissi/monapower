from django.db import models
from projects.models import Project, Tender
from finance.models import Decompte


class Notification(models.Model):
    """
    Notification unique et réutilisable pour tous les événements de
    l'application : échéances de projet, échéances de décompte (facture),
    et étapes du cycle de caution d'un appel d'offres.

    Les FK sont toutes optionnelles : une notification est rattachée à UN SEUL
    objet source (project, decompte OU tender), selon son type.

    Architecture prévue (séparation models / services / views) :
      - models.py   : structure de données uniquement (ce fichier)
      - services.py : logique de création automatique des notifications
                      (à créer dans chaque app concernée)
      - views.py    : appelle less fonctions de services.py, n'implémente
                      aucune règle métier elle-même
    """

    TYPE_CHOICES = [
        # Échéances projet
        ('reception_provisoire_1mois', 'Réception provisoire — J-1 mois'),
        ('reception_provisoire_3jours', 'Réception provisoire — J-3 jours'),
        ('reception_definitive_1mois', 'Réception définitive — J-1 mois'),
        ('reception_definitive_3jours', 'Réception définitive — J-3 jours'),
        # Échéance décompte
        ('facture_decompte', 'Préparer la facture du décompte'),
        ('appel_offres', 'Échéance d’appel d’offres'),
        ('retard_projet', 'Projet en retard'),
        ('paiement_en_attente', 'Règlement en attente (démo)'),
        # Cycle caution (appel d'offres)
        ('remboursement_caution_provisoire', 'Demander le remboursement de la caution provisoire'),
        ('preparation_caution_definitive', 'Préparer la caution définitive'),
    ]

    type_notification = models.CharField(max_length=40, choices=TYPE_CHOICES)
    message = models.TextField()
    date_echeance = models.DateField()
    is_read = models.BooleanField(default=False)

    # Source de la notification — une seule FK est renseignée selon le cas
    project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                 null=True, blank=True, related_name='notifications')
    decompte = models.ForeignKey(Decompte, on_delete=models.CASCADE,
                                  null=True, blank=True, related_name='notifications')
    tender = models.ForeignKey(Tender, on_delete=models.CASCADE,
                                null=True, blank=True, related_name='notifications')

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        ordering = ['date_echeance']

    def __str__(self):
        return f"{self.get_type_notification_display()} — échéance {self.date_echeance}"


# TODO (dashboard/services.py — à créer) :
# Fonctions de génération automatique des notifications, à exécuter
# périodiquement (commande de gestion Django planifiée, ou déclenchées
# à la sauvegarde d'un Project/Decompte/Tender) :
#
#   - generer_notifications_reception(project)
#       -> crée les 4 notifications d'échéance (provisoire/définitive,
#          J-1 mois / J-3 jours) à partir de
#          project.date_reception_provisoire et project.date_reception_definitive
#
#   - generer_notification_facture(decompte)
#       -> crée la notification "facture_decompte" 3 jours avant decompte.date_fin
#
#   - generer_notifications_caution(tender)
#       -> applique le cycle décrit par le gérant selon tender.statut :
#          refusé  -> notification "remboursement_caution_provisoire"
#          accepté -> notification "preparation_caution_definitive", puis
#                     une fois caution_definitive_preparee coché,
#                     notification "remboursement_caution_provisoire"
#
# TODO (dashboard/services.py — agrégats pour le tableau de bord) :
#   - statistiques_globales()
#       -> nombre d'appels d'offres par statut, projets en cours/terminés,
#          notifications non lues
#   - projets_les_plus_rentables(n=5)
#       -> dépend de finance.services.rentabilite(), à construire une fois
#          les calculs financiers confirmés (voir finance/models.py)
