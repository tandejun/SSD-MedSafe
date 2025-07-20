from django.contrib import admin
from django.urls import path
from . import views

app_name = 'health_records'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('upload/medical/', views.upload_medical_record, name='upload_medical'),
    path('upload/prescription/', views.upload_prescription, name='upload_prescription'),
    path('refill-status/', views.refill_status, name='refill_status'),
    path('list/medical/', views.list_medical_records, name='list_medical'),
    path('list/prescription/', views.list_prescriptions, name='list_prescription'),
    path('decrypt/medical/<uuid:record_id>/', views.decrypt_medical, name='decrypt_medical'),
    path('decrypt/prescription/<uuid:prescription_id>/', views.decrypt_prescription, name='decrypt_prescription'),
]