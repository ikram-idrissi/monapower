from django.contrib import admin
from .models import Tender, Project


@admin.register(Tender)
class TenderAdmin(admin.ModelAdmin):
    list_display = ('reference', 'objet', 'organisme', 'mode_selection', 'statut', 'date_soumission')
    search_fields = ('reference', 'objet', 'organisme')
    list_filter = ('statut', 'mode_selection')
    ordering = ('-date_soumission',)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('reference', 'objet', 'maitre_ouvrage', 'date_commencement', 'statut', 'nombre_decomptes')
    search_fields = ('reference', 'objet', 'maitre_ouvrage')
    list_filter = ('statut',)
    ordering = ('-date_commencement',)