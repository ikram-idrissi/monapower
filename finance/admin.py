from django.contrib import admin
from .models import Decompte, Expense, ChiffreAffaire


@admin.register(Decompte)
class DecompteAdmin(admin.ModelAdmin):
    list_display = (
        'project',
        'numero',
        'date_debut',
        'date_fin',
        'montant_cumule',
        'facture_envoyee',
    )
    search_fields = ('project__reference', 'project__objet')
    list_filter = ('facture_envoyee',)
    ordering = ('project', 'numero')


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = (
        'project',
        'categorie',
        'montant',
        'date_depense',
    )
    search_fields = ('project__reference', 'description')
    list_filter = ('categorie',)
    ordering = ('-date_depense',)


@admin.register(ChiffreAffaire)
class ChiffreAffaireAdmin(admin.ModelAdmin):
    list_display = ('entreprise', 'annee', 'montant')
    list_filter = ('entreprise', 'annee')
    ordering = ('entreprise', 'annee')