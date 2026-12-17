from django.urls import path

from . import views

m, o, p = views.MatterViewSet.as_view, views.OrderViewSet.as_view, views.ProceedingViewSet.as_view
urlpatterns = [
    path('matters', m({'get': 'list', 'post': 'create'})),
    path('matters/<str:pk>', m({'get': 'retrieve', 'patch': 'partial_update', 'delete': 'destroy'})),
    path('matters/<str:pk>/approve', m({'post': 'approve'})),
    path('matters/<str:pk>/mortgage', m({'put': 'mortgage'})),
    path('matters/<str:pk>/grants', m({'post': 'grants'})),
    path('matters/<str:pk>/notes', m({'post': 'notes'})),
    path('matters/<str:pk>/notes/<str:index>', m({'delete': 'delete_note'})),
    path('orders', o({'get': 'list', 'post': 'create'})),
    path('orders/<str:pk>', o({'patch': 'partial_update', 'delete': 'destroy'})),
    path('proceedings', p({'get': 'list', 'post': 'create'})),
    path('proceedings/<str:pk>', p({'patch': 'partial_update', 'delete': 'destroy'})),
    path('case-tracker', views.CaseTrackerView.as_view()),
]
