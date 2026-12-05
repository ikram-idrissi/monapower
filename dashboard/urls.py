from django.urls import path
from . import views

urlpatterns = [

    path('', views.dashboard_general, name='dashboard_general'),
    
    path('project/<int:pk>/', views.project_dashboard, name='project_dashboard'),

    path('notifications/', views.notification_list, name='notification_list'),

    path('notifications/add/', views.notification_add, name='notification_add'),

    path('notifications/<int:pk>/edit/', views.notification_edit, name='notification_edit'),

    path('notifications/<int:pk>/delete/', views.notification_delete, name='notification_delete'),

]