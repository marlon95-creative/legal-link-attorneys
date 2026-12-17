from django.urls import include, path

from common.views import health

urlpatterns = [
    path('api/v1/health', health),
    path('api/v1/', include('accounts.urls')),
    path('api/v1/', include('crm.urls')),
    path('api/v1/', include('matters.urls')),
    path('api/v1/', include('documents.urls')),
    path('api/v1/', include('work.urls')),
    path('api/v1/', include('billing.urls')),
    path('api/v1/', include('portal.urls')),
    path('api/v1/', include('directory.urls')),
]
handler404 = 'common.views.not_found'
handler500 = 'common.views.server_error'
