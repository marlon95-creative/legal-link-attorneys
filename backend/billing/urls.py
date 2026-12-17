from django.urls import path

from . import views

i, p, x, q, t = (views.InvoiceViewSet.as_view, views.PaymentViewSet.as_view, views.ExpenseViewSet.as_view, views.QuoteViewSet.as_view, views.TimeEntryViewSet.as_view)
urlpatterns = [
    path('invoices', i({'get': 'list', 'post': 'create'})),
    path('invoices/<str:pk>', i({'delete': 'destroy'})),
    path('invoices/<str:pk>/payments', i({'post': 'payments'})),
    path('payments', p({'get': 'list'})),
    path('payments/<str:pk>', p({'delete': 'destroy'})),
    path('expenses', x({'get': 'list', 'post': 'create'})),
    path('expenses/<str:pk>', x({'delete': 'destroy'})),
    path('quotes', q({'get': 'list', 'post': 'create'})),
    path('quotes/<str:pk>', q({'delete': 'destroy'})),
    path('time-entries', t({'get': 'list', 'post': 'create'})),
    path('time-entries/<str:pk>', t({'delete': 'destroy'})),
]
