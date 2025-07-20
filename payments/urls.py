from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    # Bill-based payment URLs
    path('bills/', views.outstanding_bills, name='outstanding_bills'),
    path('bills/<int:bill_id>/', views.bill_detail, name='bill_detail'),
    path('bills/<int:bill_id>/pay/', views.create_payment, name='create_payment'),
    
    # Pay all bills at once
    path('pay-all/', views.create_payment_all, name='create_payment_all'),
    path('success-all/', views.payment_success_all, name='payment_success_all'),
    
    # Payment success and webhook
    path('success/<int:bill_id>/', views.payment_success, name='payment_success'),
    path('stripe/webhook/', views.stripe_webhook, name='stripe_webhook'),
]
