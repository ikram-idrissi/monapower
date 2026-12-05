from django import forms
from .models import Tender, Project


class TenderForm(forms.ModelForm):
    """
    Formulaire de création/édition d'un appel d'offres.
    Les champs de suivi du cycle de caution (mail_envoye,
    caution_provisoire_recuperee, caution_definitive_preparee) ne sont
    pas affichés ici : ils seront modifiés depuis des pages de suivi
    dédiées (dashboard), pas à la création.
    """

    class Meta:
        model = Tender
        exclude = [
            'created_at', 'updated_at',
            'mail_envoye', 'caution_provisoire_recuperee', 'caution_definitive_preparee',
        ]
        labels = {
            'reference': 'Référence',
            'objet': 'Objet',
            'organisme': 'Organisme public',
            'estimation': 'Estimation du marché (DH)',
            'montant_propose': 'Montant proposé (DH)',
            'mode_selection': 'Mode de sélection',
            'date_soumission': 'Date de soumission',
            'date_limite': 'Date limite de remise',
            'caution_provisoire': 'Caution provisoire (DH)',
            'caution_definitive': 'Caution définitive (DH)',
            'statut': 'Statut',
            'entreprise': "Entreprise",
        }
        widgets = {
            'reference': forms.TextInput(attrs={'class': 'form-control'}),
            'objet': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'organisme': forms.TextInput(attrs={'class': 'form-control'}),
            'estimation': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'montant_propose': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'mode_selection': forms.Select(attrs={'class': 'form-control'}),
            'date_soumission': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'date_limite': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'caution_provisoire': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'caution_definitive': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'statut': forms.Select(attrs={'class': 'form-control'}),
            'entreprise': forms.Select(attrs={'class': 'form-control'}),
        }


class ProjectForm(forms.ModelForm):
    """
    Formulaire de création/édition d'un projet.
    Champs non affichés :
    - nombre_decomptes, date_reception_provisoire, date_reception_definitive
      -> calculés automatiquement dans Project.save()
    - reception_provisoire_effectuee, reception_definitive_effectuee
      -> suivi géré séparément depuis une page dédiée
    """

    class Meta:
        model = Project
        exclude = [
            'created_at', 'updated_at',
            'nombre_decomptes', 'date_reception_provisoire', 'date_reception_definitive',
            'reception_provisoire_effectuee', 'reception_definitive_effectuee',
        ]
        labels = {
            'tender': "Appel d'offres lié",
            'reference': 'Référence',
            'objet': 'Objet',
            'maitre_ouvrage': "Maître d'ouvrage",
            'responsable': 'Responsable du projet',
            'avancement': "Avancement (%)",
            'date_commencement': 'Date de commencement',
            'duree_mois': 'Durée du projet (mois)',
            'montant_marche': 'Montant du marché (DH)',
            'duree_decompte_mois': "Durée d'un décompte (mois)",
            'statut': 'Statut',
        }
        widgets = {
            'tender': forms.Select(attrs={'class': 'form-control'}),
            'reference': forms.TextInput(attrs={'class': 'form-control'}),
            'objet': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'maitre_ouvrage': forms.TextInput(attrs={'class': 'form-control'}),
            'responsable': forms.TextInput(attrs={'class': 'form-control'}),
            'avancement': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'date_commencement': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'duree_mois': forms.NumberInput(attrs={'class': 'form-control'}),
            'montant_marche': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'duree_decompte_mois': forms.NumberInput(attrs={'class': 'form-control'}),
            'statut': forms.Select(attrs={'class': 'form-control'}),
        }
