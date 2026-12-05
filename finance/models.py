from django.db import models
from uuid import uuid4
from projects.models import Project
from .validators import validate_pdf


def decompte_pdf_upload_path(instance, filename):
    return f"finance/decomptes/{uuid4().hex}.pdf"




class Decompte(models.Model):
    """
    Décompte cumulatif d'un projet.

    Règle confirmée : le 1er décompte démarre à la date de commencement
    du projet ; chaque décompte suivant démarre le lendemain de la fin
    du précédent. Cette logique d'enchaînement séquentiel sera implémentée
    dans finance/services.py au moment de la création d'un nouveau décompte
    (voir TODO ci-dessous), une fois la question nombre/durée tranchée
    dans Project (voir TODO dans projects/models.py).

    TODO (règles métier non confirmées — ne pas coder de logique dessus) :
    - Les montants des décomptes sont-ils en HT ou en TTC ?
    - Le dernier décompte doit-il obligatoirement être égal au
      montant total du marché (Project.montant_marche) ?
    - Que représentent exactement les 20 % de garantie évoqués par le
      gérant (retenue de garantie sur chaque décompte ? sur le dernier
      uniquement ? lien avec la caution définitive ?) — à clarifier avant
      d'ajouter le moindre champ ou calcul lié à ce taux.
    """

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='decomptes')
    numero = models.PositiveIntegerField()
    date_debut = models.DateField()
    date_fin = models.DateField()
    montant_cumule = models.DecimalField(
        max_digits=15, decimal_places=2,
        help_text="Montant cumulé jusqu'à ce décompte (pas le montant de la seule tranche)"
    )
    revision_prix = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        help_text="Révision des prix (+ ou -)"
    )
    penalite_retard = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        help_text="Pénalité de retard (toujours positive, sera déduite automatiquement)"
    )
    facture_envoyee = models.BooleanField(default=False)
    document_pdf = models.FileField(
        upload_to=decompte_pdf_upload_path,
        blank=True,
        validators=[validate_pdf],
        verbose_name="Document PDF",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Décompte"
        verbose_name_plural = "Décomptes"
        ordering = ['project', 'numero']
        unique_together = [['project', 'numero']]

    def __str__(self):
        return f"Décompte n°{self.numero} — {self.project.reference}"


class Expense(models.Model):
    """
    Dépense rattachée à un projet.

    Ce modèle reste volontairement une simple table de saisie : il ne
    porte aucune méthode de calcul (total, pourcentage par catégorie, etc.).
    Ces calculs sont des agrégations transversales (somme sur plusieurs
    lignes, comparaison avec les décomptes) qui appartiennent à la couche
    service, pas au modèle — voir TODO dans dashboard/models.py et
    finance/services.py (à créer).
    """

    CATEGORIE_CHOICES = [
        ('main_oeuvre', "Main d'œuvre"),
        ('beton', 'Béton'),
        ('ciment', 'Ciment'),
        ('materiel', 'Matériel'),
        ('transport', 'Transport'),
        ('location_equipement', "Location d'équipements"),
        ('autre', 'Autre'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='expenses')
    categorie = models.CharField(
        max_length=100,
        choices=CATEGORIE_CHOICES,
        blank=True
    )

    categorie_personnalisee = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="À remplir uniquement si la catégorie n'existe pas dans la liste."
    )
    description = models.CharField(max_length=255, blank=True)
    montant = models.DecimalField(max_digits=15, decimal_places=2)
    date_depense = models.DateField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Dépense"
        verbose_name_plural = "Dépenses"
        ordering = ['-date_depense']

    @property
    def categorie_affichee(self):
        if self.categorie_personnalisee:
            return self.categorie_personnalisee

        if self.categorie:
            return self.get_categorie_display()

        return ""

    def __str__(self):
        nom_categorie = (
            self.categorie_personnalisee
            if self.categorie_personnalisee
            else self.get_categorie_display()
        )

        return f"{nom_categorie} — {self.montant} DH ({self.project.reference})"


# TODO (finance/services.py — à créer) :
# Couche de calcul séparée des modèles, responsable de :
#   - total_depenses(project)            -> somme des Expense du projet
#   - depenses_par_categorie(project)    -> dict {categorie: montant} pour
#                                            les diagrammes du dashboard (% béton,
#                                            % main d'œuvre, % transport, etc.)
#   - montant_total_decompte(project)    -> dernier Decompte.montant_cumule
#   - montant_restant(project)           -> Project.montant_marche - montant exécuté
#   - rentabilite(project)               -> montant exécuté - total_depenses
#                                            (formule exacte à confirmer une fois
#                                            HT/TTC et règle des 20% tranchées)
#
# Ces fonctions prendront un objet Project et retourneront des valeurs
# simples (Decimal, dict) consommables directement par les vues du dashboard.
class ChiffreAffaire(models.Model):
    ENTREPRISE_CHOICES = [
        ('MONAPOWER', 'MONAPOWER SARL'),
        ('MOURAD', 'Mourad Traitement'),
    ]

    entreprise = models.CharField(
        max_length=20,
        choices=ENTREPRISE_CHOICES
    )

    annee = models.PositiveIntegerField()

    montant = models.DecimalField(
        max_digits=15,
        decimal_places=2
    )

    class Meta:
        unique_together = ['entreprise', 'annee']
        ordering = ['annee']

    
