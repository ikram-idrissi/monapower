from django.contrib import admin
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('type_notification', 'date_echeance', 'is_read', 'project', 'decompte', 'tender')
    search_fields = ('message', 'project__reference', 'tender__reference')
    list_filter = ('type_notification', 'is_read')
    ordering = ('date_echeance',)