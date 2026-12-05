from django.urls import path
from . import views


urlpatterns = [
    # Décomptes
    path('decomptes/', views.decompte_list, name='decompte_list'),
    path('decomptes/add/', views.decompte_add, name='decompte_add'),
    path('decomptes/<int:pk>/edit/', views.decompte_edit, name='decompte_edit'),
    path('decomptes/<int:pk>/delete/', views.decompte_delete, name='decompte_delete'),

    # Dépenses
    path('expenses/', views.expense_list, name='expense_list'),
    path('expenses/add/', views.expense_add, name='expense_add'),
    path('expenses/<int:pk>/edit/', views.expense_edit, name='expense_edit'),
    path('expenses/<int:pk>/delete/', views.expense_delete, name='expense_delete'),
]