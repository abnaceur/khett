from django.urls import include, path
from ciso_assistant.urls import urlpatterns as upstream_patterns
urlpatterns = [path('api/khett/', include('khett.urls')), *upstream_patterns]
