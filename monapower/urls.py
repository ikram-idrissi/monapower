from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse

urlpatterns = [
    path('healthz/', lambda request: JsonResponse({'status': 'ok'}), name='healthz'),
    path('admin/', admin.site.urls),

    # Authentification native Django
    path(
    'login/',
    auth_views.LoginView.as_view(
        template_name='registration/login.html',
        redirect_authenticated_user=True
    ),
    name='login'
),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('', include('document_processing.urls')),

    path('', include('projects.urls')),
    path('', include('finance.urls')),
    path('', include('dashboard.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
