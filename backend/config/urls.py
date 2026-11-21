from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    # Páginas beta para revisar los datos (temporales, sin diseño).
    path('beta/', include('beta.urls')),
    # API para el frontend (Next.js la llama como /api/... a través de su proxy).
    path('api/', include('api.urls')),
    path('', RedirectView.as_view(url='/beta/', permanent=False)),
]
