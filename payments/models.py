from django.db import models
from django.conf import settings
from decimal import Decimal
from django.utils import timezone
import random
import string
import secrets

class Bill(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Payment'),
        ('paid', 'Paid'),
        ('overdue', 'Overdue'),
        ('cancelled', 'Cancelled'),
    ]

    # Bill information
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bills')
    refill_request = models.OneToOneField('prescriptions.RefillRequest', on_delete=models.CASCADE, related_name='bill')
    
    # Bill details
    bill_number = models.CharField(max_length=20, unique=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Dates
    issue_date = models.DateTimeField(auto_now_add=True)
    due_date = models.DateTimeField()
    paid_date = models.DateTimeField(null=True, blank=True)
    
    # Additional info
    notes = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-issue_date']
    
    def __str__(self):
        return f"Bill {self.bill_number} - {self.patient.username} - ${self.total_amount}"
    
    def save(self, *args, **kwargs):
        if not self.bill_number:
            self.bill_number = self.generate_bill_number()
        if not self.due_date:
            # Set due date to 30 days from issue date
            self.due_date = timezone.now() + timezone.timedelta(days=30)
        super().save(*args, **kwargs)
    
    def generate_bill_number(self):
        """Generate a unique bill number"""
        while True:
            # Format: BILL-YYYYMMDD-XXXX (where XXXX is random)
            date_part = timezone.now().strftime('%Y%m%d')
            random_part = ''.join(secrets.choice(string.digits) for _ in range(6))
            bill_number = f"BILL-{date_part}-{random_part}"
            
            if not Bill.objects.filter(bill_number=bill_number).exists():
                return bill_number
    
    def get_status_display_badge(self):
        """Return Bootstrap badge class for status"""
        badges = {
            'pending': 'bg-warning text-dark',
            'paid': 'bg-success',
            'overdue': 'bg-danger',
            'cancelled': 'bg-secondary'
        }
        return badges.get(self.status, 'bg-secondary')

    def is_overdue(self):
        """Check if bill is overdue"""
        return self.status == 'pending' and timezone.now() > self.due_date
    
    def calculate_total(self):
        """Calculate total amount from bill items"""
        total = sum(item.total_price for item in self.items.all() if item.total_price)
        self.total_amount = total
        self.save(update_fields=['total_amount'])
        return total

class BillItem(models.Model):
    bill = models.ForeignKey(Bill, on_delete=models.CASCADE, related_name='items')
    medication_name = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.CharField(max_length=500, blank=True)  # e.g., "30 days supply"
    
    def __str__(self):
        return f"{self.medication_name} x {self.quantity}"

class Payment(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]

    # Payment information
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='payments')
    bill = models.OneToOneField(Bill, on_delete=models.CASCADE, related_name='payment', null=True, blank=True)
    
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='USD')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Stripe fields (for future integration)
    stripe_payment_intent_id = models.CharField(max_length=200, blank=True, null=True)
    stripe_session_id = models.CharField(max_length=200, blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Payment {self.id} - Bill {self.bill.bill_number} - ${self.amount} ({self.status})"
    
    def get_status_display(self):
        """Return human-readable status"""
        return dict(self.STATUS_CHOICES).get(self.status, self.status)
