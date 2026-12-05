from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
import calendar


def add_months(start_date, months):
    """
    Ajoute un nombre de mois à une date, sans dépendance externe.

    Pourquoi pas dateutil.relativedelta ?
    Le seul calcul nécessaire ici est "date + N mois" avec ajustement
    de fin de mois (ex: 31 janvier + 1 mois = 28/29 février, pas le 3 mars).
    La bibliothèque standard `calendar` suffit largement pour ce besoin
    précis — pas besoin d'ajouter une dépendance externe au projet pour
    une seule fonction de quelques lignes.
    """
    month = start_date.month - 1 + months
    year = start_date.year + month // 12
    month = month % 12 + 1
    # Borne le jour au dernier jour du mois cible (ex: 31 -> 28/29/30)
    day = min(start_date.day, calendar.monthrange(year, month)[1])
    return start_date.replace(year=year, month=month, day=day)


class Tender(models.Model):
    """
    Appel d'offres soumis par l'entreprise à un organisme public.
    Le statut détermine le cycle de notifications (caution provisoire/définitive)
    dont la génération automatique sera implémentée dans projects/services.py
    (voir TODO dans dashboard/models.py).
    """

    MODE_SELECTION_CHOICES = [
        ('moins_disant', 'Moins-disant'),
        ('mieux_disant', 'Mieux-disant'),
    ]

    ENTREPRISE_CHOICES = [
        ('MONAPOWER', 'MONAPOWER SARL'),
        ('MOURAD', 'Mourad Traitement'),
    ]

    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('accepte', 'Accepté'),
        ('refuse', 'Refusé'),
    ]

    # --- Informations générales ---
    entreprise = models.CharField(max_length=20,choices=ENTREPRISE_CHOICES,default='MONAPOWER')
    reference = models.CharField(max_length=100, unique=True)
    objet = models.TextField()
    organisme = models.CharField(max_length=200)
    estimation = models.DecimalField(max_digits=15, decimal_places=2,
                                      help_text="Estimation du marché par l'organisme public")
    montant_propose = models.DecimalField(max_digits=15, decimal_places=2,
                                           help_text="Montant proposé par l'entreprise")
    mode_selection = models.CharField(max_length=20, choices=MODE_SELECTION_CHOICES)
    date_soumission = models.DateField(default=timezone.now)
    date_limite = models.DateField(null=True, blank=True, help_text="Date limite de remise des offres")

    # --- Cautions ---
    caution_provisoire = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    caution_definitive = models.DecimalField(max_digits=15, decimal_places=2, default=0)

    # --- Statut et suivi du cycle de caution ---
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')

    # Cas "refusé" : suivi du remboursement de la caution provisoire
    mail_envoye = models.BooleanField(
        default=False,
        help_text="Mail de demande de remboursement de la caution provisoire envoyé"
    )
    caution_provisoire_recuperee = models.BooleanField(
        default=False,
        help_text="Caution provisoire effectivement récupérée"
    )

    # Cas "accepté" : préparation de la caution définitive avant de
    # déclencher la récupération de la provisoire
    caution_definitive_preparee = models.BooleanField(
        default=False,
        help_text="Caution définitive préparée (déclenche la demande de "
                   "remboursement de la caution provisoire)"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Appel d'offres"
        verbose_name_plural = "Appels d'offres"
        ordering = ['-date_soumission']

    def __str__(self):
        return f"{self.reference} — {self.objet[:50]}"


class Project(models.Model):
    """
    Projet créé à partir d'un appel d'offres accepté.
    Les dates de réception provisoire/définitive sont calculées
    automatiquement à partir de la date de commencement et de la durée.
    """

    STATUT_CHOICES = [
        ('en_cours', 'En cours'),
        ('termine', 'Terminé'),
    ]

    tender = models.ForeignKey(
        Tender,
        on_delete=models.CASCADE,
        related_name='projects'
    )

    # --- Informations générales ---
    reference = models.CharField(max_length=100, unique=True)
    objet = models.TextField()
    maitre_ouvrage = models.CharField(max_length=200)
    responsable = models.CharField(max_length=150, blank=True, null=True)
    avancement = models.DecimalField(
        max_digits=5, decimal_places=2, blank=True, null=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Avancement physique estimé, de 0 à 100 %"
    )
    date_commencement = models.DateField()
    duree_mois = models.PositiveIntegerField(help_text="Durée du projet en mois")
    montant_marche = models.DecimalField(max_digits=15, decimal_places=2)

    # --- Paramètres des décomptes ---
    # Le gérant saisit duree_mois (déjà défini plus haut) et duree_decompte_mois.
    # nombre_decomptes est calculé automatiquement (voir save()), il n'est
    # plus saisi manuellement.
    duree_decompte_mois = models.PositiveIntegerField(
        help_text="Durée d'un décompte en mois"
    )
    nombre_decomptes = models.PositiveIntegerField(
        null=True, blank=True, editable=False,
        help_text="Nombre total de décomptes, calculé automatiquement "
                   "(duree_mois / duree_decompte_mois)"
    )

    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_cours')

    # --- Dates calculées automatiquement (non éditables manuellement) ---
    date_reception_provisoire = models.DateField(null=True, blank=True, editable=False)
    date_reception_definitive = models.DateField(null=True, blank=True, editable=False)

    # --- Suivi manuel de la réalisation effective des réceptions ---
    # Les dates ci-dessus sont des échéances PRÉVUES (calculées). Ces deux
    # cases à cocher indiquent si la réception a réellement eu lieu —
    # utile pour le tableau de bord (ex: "réception prévue mais pas encore
    # actée" est un cas différent de "réception effectuée").
    reception_provisoire_effectuee = models.BooleanField(
        default=False,
        help_text="La réception provisoire a effectivement eu lieu"
    )
    reception_definitive_effectuee = models.BooleanField(
        default=False,
        help_text="La réception définitive a effectivement eu lieu"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Projet"
        verbose_name_plural = "Projets"
        ordering = ['-date_commencement']

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.duree_mois and self.duree_decompte_mois:
            if self.duree_decompte_mois > self.duree_mois:
                raise ValidationError({
                    'duree_decompte_mois':
                        "La durée d'un décompte ne peut pas dépasser la durée du projet."
                })
            if self.duree_mois % self.duree_decompte_mois != 0:
                raise ValidationError({
                    'duree_decompte_mois':
                        f"La durée du projet ({self.duree_mois} mois) doit être "
                        f"divisible par la durée d'un décompte ({self.duree_decompte_mois} mois)."
                })

    def save(self, *args, **kwargs):
        # Calcul automatique du nombre de décomptes
        if self.duree_mois and self.duree_decompte_mois:
            self.nombre_decomptes = self.duree_mois // self.duree_decompte_mois

        # Réception provisoire = date de fin du projet
        if self.date_commencement and self.duree_mois:
            self.date_reception_provisoire = add_months(self.date_commencement, self.duree_mois)
            # Réception définitive = provisoire + 1 an
            self.date_reception_definitive = add_months(self.date_reception_provisoire, 12)

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reference} — {self.objet[:50]}"
