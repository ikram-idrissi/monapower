from django import forms
from .models import Notification
from django import forms
from projects.models import Project, Tender


class NotificationForm(forms.ModelForm):

    class Meta:
        model = Notification
        exclude = ['created_at', 'is_read']

        labels = {
            'type_notification': 'Type de notification',
            'message': 'Message',
            'date_echeance': "Date d'échéance",
            'project': 'Projet concerné',
            'decompte': 'Décompte concerné',
            'tender': "Appel d'offres concerné",
        }

        widgets = {
            'type_notification': forms.Select(attrs={'class': 'form-control'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'date_echeance': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'project': forms.Select(attrs={'class': 'form-control'}),
            'decompte': forms.Select(attrs={'class': 'form-control'}),
            'tender': forms.Select(attrs={'class': 'form-control'}),
        }


class SuiviProjetForm(forms.ModelForm):

    class Meta:
        model = Project
        fields = [
            "reception_provisoire_effectuee",
            "reception_definitive_effectuee",
        ]


class SuiviTenderForm(forms.ModelForm):

    class Meta:
        model = Tender
        fields = [
            "caution_definitive_preparee",
            "caution_provisoire_recuperee",
        ]