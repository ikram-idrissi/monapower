from django.urls import path

from . import views

app_name = 'document_processing'

urlpatterns = [
    path('documents/', views.document_list, name='list'),
    path('documents/upload/', views.document_upload, name='upload'),
    path('documents/<int:pk>/', views.document_detail, name='detail'),
    path('documents/<int:pk>/review/', views.document_review, name='review'),
]
