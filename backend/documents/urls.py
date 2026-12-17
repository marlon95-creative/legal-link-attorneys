from django.urls import path

from . import views

d = views.DocumentViewSet.as_view
urlpatterns = [
    path('documents', d({'get': 'list', 'post': 'create'})),
    path('documents/generate', d({'post': 'generate'})),
    path('documents/<str:pk>', d({'patch': 'partial_update', 'delete': 'destroy'})),
    path('documents/<str:pk>/versions', d({'post': 'add_version'})),
    path('documents/<str:pk>/versions/<str:v>/file', d({'get': 'download'})),
    path('documents/<str:pk>/advance', d({'post': 'advance'})),
    path('document-templates', views.TemplateListView.as_view()),
]
