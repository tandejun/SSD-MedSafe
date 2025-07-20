from django.urls import path
from . import views

app_name = 'pharmacist'

urlpatterns = [
    path('dashboard/', views.pharmacist_dashboard, name='dashboard'),
    path('inventory/', views.inventory_view, name='inventory'),
    path('inventory/add/', views.add_medication, name='add_medication'),
    path('inventory/update/<int:medication_id>/', views.update_inventory, name='update_inventory'),
    path('refills/', views.refill_requests_view, name='refill_requests'),
    path('refills/<int:request_id>/', views.refill_request_detail, name='refill_request_detail'),
    path('prescriptions/', views.prescriptions_view, name='prescriptions'),
    path('prescriptions/<uuid:prescription_id>', views.prescription_detail, name='prescription_detail'),
    path('prescriptions/<uuid:prescription_id>/update-status/', views.update_prescription_status, name='update_prescription_status'),
    path('refill/<int:refill_id>/update-status/', views.update_refill_status, name='update_refill_status')
]
