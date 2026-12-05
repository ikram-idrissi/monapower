from django import forms
from .models import Decompte, Expense
from .validators import validate_pdf


class DecompteForm(forms.ModelForm):
    """Formulaire de création/édition d'un décompte."""

    document_pdf = forms.FileField(
        label="Document PDF",
        required=False,
        help_text="PDF uniquement, 10 Mo maximum. Sélectionnez un nouveau fichier pour remplacer le document actuel.",
        validators=[validate_pdf],
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.pdf,application/pdf'}),
    )

    class Meta:
        model = Decompte
        exclude = ['created_at']
        labels = {
            'project': 'Projet',
            'numero': 'Numéro du décompte',
            'date_debut': 'Date de début',
            'date_fin': 'Date de fin',
            'montant_cumule': 'Montant cumulé (DH)',
            'penalite_retard': 'Pénalité de retard (DH)',
            'facture_envoyee': 'Facture envoyée',
        }
        widgets = {
            'project': forms.Select(attrs={'class': 'form-control'}),
            'numero': forms.NumberInput(attrs={'class': 'form-control'}),
            'date_debut': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'date_fin': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'montant_cumule': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'penalite_retard': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'step': '0.01'
                }
            ),
            'facture_envoyee': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class ExpenseForm(forms.ModelForm):
    """Formulaire de création/édition d'une dépense."""

    class Meta:
        model = Expense
        exclude = ['created_at']
        labels = {
            'project': 'Projet',
            'categorie': 'Catégorie',
            'categorie_personnalisee': 'Autre catégorie',
            'description': 'Description',
            'montant': 'Montant (DH)',
            'date_depense': 'Date de la dépense',
            'revision_prix': 'Révision des prix (DH)',
        }
        widgets = {
            'project': forms.Select(attrs={'class': 'form-control'}),
            'categorie': forms.Select(attrs={'class': 'form-control'}),
            'categorie_personnalisee': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': "Écrire une autre catégorie (optionnel)"
                }
            ),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'montant': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'date_depense': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'revision_prix': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'step': '0.01'
                }
            ),
        }
