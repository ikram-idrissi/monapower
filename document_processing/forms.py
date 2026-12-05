import json

from django import forms

from .models import DocumentRecord


class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = DocumentRecord
        fields = ['file', 'document_type', 'project', 'tender', 'decompte']
        widgets = {
            'file': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': 'application/pdf'}),
            'document_type': forms.Select(attrs={'class': 'form-select'}),
            'project': forms.Select(attrs={'class': 'form-select'}),
            'tender': forms.Select(attrs={'class': 'form-select'}),
            'decompte': forms.Select(attrs={'class': 'form-select'}),
        }


class DocumentReviewForm(forms.Form):
    reviewed_data = forms.CharField(
        label='Données extraites corrigées (JSON)',
        widget=forms.Textarea(attrs={'class': 'form-control font-monospace', 'rows': 14}),
    )
    decision = forms.ChoiceField(
        choices=[
            ('', 'Choisissez une décision'),
            (DocumentRecord.REVIEW_APPROVED, 'Valider ces données'),
            (DocumentRecord.REVIEW_CORRECTION, 'Signaler une correction nécessaire'),
        ],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    def __init__(self, *args, document, **kwargs):
        initial = kwargs.pop('initial', {})
        initial.setdefault(
            'reviewed_data',
            json.dumps(document.data_for_display or {}, ensure_ascii=False, indent=2),
        )
        super().__init__(*args, initial=initial, **kwargs)

    def clean_reviewed_data(self):
        try:
            value = json.loads(self.cleaned_data['reviewed_data'])
        except (TypeError, json.JSONDecodeError) as exc:
            raise forms.ValidationError('Saisissez un objet JSON valide.') from exc
        if not isinstance(value, dict):
            raise forms.ValidationError('Le résultat JSON doit être un objet.')
        return value
