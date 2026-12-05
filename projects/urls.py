from django.urls import path
from . import views


urlpatterns = [
    # Appels d'offres
    path('tenders/', views.tender_list, name='tender_list'),
    path('tenders/add/', views.tender_add, name='tender_add'),
    path('tenders/<int:pk>/edit/', views.tender_edit, name='tender_edit'),
    path('tenders/<int:pk>/delete/', views.tender_delete, name='tender_delete'),

    # Projets
    path('projects/', views.project_list, name='project_list'),
    path('projects/add/', views.project_add, name='project_add'),
    path('projects/<int:pk>/edit/', views.project_edit, name='project_edit'),
    path('projects/<int:pk>/delete/', views.project_delete, name='project_delete'),
]