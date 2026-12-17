from django.urls import path

from . import views

users = views.UserViewSet.as_view
urlpatterns = [
    path('auth/login', views.LoginView.as_view()),
    path('auth/logout', views.LogoutView.as_view()),
    path('auth/session', views.SessionView.as_view()),
    path('auth/me', views.MeView.as_view()),
    path('auth/change-password', views.ChangePasswordView.as_view()),
    path('auth/profile', views.ProfileView.as_view()),
    path('users', users({'get': 'list', 'post': 'create'})),
    path('users/<str:pk>', users({'patch': 'partial_update', 'delete': 'destroy'})),
    path('users/<str:pk>/reset-password', users({'post': 'reset_password'})),
]
