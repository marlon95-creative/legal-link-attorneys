from django.urls import path

from . import views

clients, leads = views.ClientViewSet.as_view, views.LeadViewSet.as_view
urlpatterns = [
    path('clients', clients({'get': 'list', 'post': 'create'})),
    path('clients/<str:pk>', clients({'get': 'retrieve', 'patch': 'partial_update', 'delete': 'destroy'})),
    path('clients/<str:pk>/contacts', clients({'post': 'add_contact'})),
    path('clients/<str:pk>/contacts/<str:index>', clients({'patch': 'edit_contact', 'delete': 'delete_contact'})),
    path('leads', leads({'get': 'list'})),
    path('leads/<str:pk>', leads({'patch': 'partial_update', 'delete': 'destroy'})),
    path('leads/<str:pk>/claim', leads({'post': 'claim'})),
    path('conflicts/check', views.ConflictCheckView.as_view()),
    path('public/service-requests', views.ServiceRequestView.as_view()),
]
