from django.urls import path

from . import views

t, e, d, m = views.TaskViewSet.as_view, views.EventViewSet.as_view, views.DeadlineViewSet.as_view, views.MessageViewSet.as_view
n, pn = views.NoticeViewSet.as_view, views.PrivateNoteViewSet.as_view
urlpatterns = [
    path('tasks', t({'get': 'list', 'post': 'create'})),
    path('tasks/<str:pk>', t({'patch': 'partial_update', 'delete': 'destroy'})),
    path('tasks/<str:pk>/subtasks', t({'post': 'add_subtask'})),
    path('tasks/<str:pk>/subtasks/<str:index>', t({'patch': 'toggle_subtask'})),
    path('tasks/<str:pk>/comments', t({'post': 'add_comment'})),
    path('events', e({'get': 'list', 'post': 'create'})),
    path('events/<str:pk>', e({'patch': 'partial_update', 'delete': 'destroy'})),
    path('deadlines', d({'get': 'list', 'post': 'create'})),
    path('deadlines/<str:pk>', d({'patch': 'partial_update', 'delete': 'destroy'})),
    path('messages', m({'get': 'list', 'post': 'create'})),
    path('messages/<str:pk>', m({'delete': 'destroy'})),
    path('notices', n({'get': 'list', 'post': 'create'})),
    path('notices/read', n({'post': 'mark_read'})),
    path('notices/<str:pk>', n({'delete': 'destroy'})),
    path('my/notes', pn({'get': 'list', 'post': 'create'})),
    path('my/notes/<str:pk>', pn({'patch': 'partial_update', 'delete': 'destroy'})),
    path('matters/<str:pk>/messages/read', m({'post': 'mark_read'})),
]
