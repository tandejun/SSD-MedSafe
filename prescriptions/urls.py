from django.urls import path
from . import views

app_name = 'prescriptions'

urlpatterns = [
    path('refill/<uuid:prescription_id>/', views.create_refill_request, name='create_refill'),
    path('refill/success/', views.refill_success, name='refill_success'),
    path('refill/history/', views.refill_history, name='refill_history'),
]