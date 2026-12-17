from django.urls import path

from . import views

l = views.LawyerViewSet.as_view
urlpatterns = [
    path('public/lawyers', views.PublicLawyers.as_view()),
    path('public/lawyers/<str:pk>/photo', views.PublicLawyerPhoto.as_view()),
    path('lawyers', l({'get': 'list', 'post': 'create'})),
    path('lawyers/<str:pk>', l({'patch': 'partial_update', 'delete': 'destroy'})),
    path('lawyers/<str:pk>/photo', l({'post': 'photo', 'delete': 'delete_photo'})),
]
