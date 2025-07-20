from django.db import models
from django.conf import settings
from health_records.models import Prescription
from medications.models import Medication

class PrescriptionItem(models.Model):
    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name='items')
    medication = models.ForeignKey(Medication, on_delete=models.CASCADE)
    dosage = models.CharField(max_length=50)
    route = models.CharField(max_length=50)
    frequency = models.CharField(max_length=100)
    instructions = models.TextField(blank=True, null=True)
    duration_days = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.medication.name} - {self.dosage} for {self.duration_days} days"
    
    def total_requested_days(self):
        return sum(
            item.requested_days
            for item in self.refillitem_set.all()
        )

    def remaining_days(self):
        return max(self.duration_days - self.total_requested_days(), 0)

class RefillRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('preparing', 'Preparing to Ship'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
    ]

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default='pending',
        null=False,
        blank=False
    )

    rejection_reason = models.TextField(blank=True, null=True)
    
    # Accountability fields - track which pharmacist made the decision
    decision_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='refill_decisions',
        help_text="Pharmacist who approved/rejected this request"
    )
    decision_date = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the decision was made"
    )
    
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Refill by {self.patient.username} on {self.created_at.date()}"
    
    def get_status_display_badge(self):
        """Return the appropriate CSS badge class for the current status"""
        status_badges = {
            'pending': 'bg-warning text-dark',
            'approved': 'bg-success',
            'rejected': 'bg-danger',
            'preparing': 'bg-info',
            'shipped': 'bg-primary',
            'delivered': 'bg-success',
        }
        return status_badges.get(self.status, 'bg-secondary')

class RefillItem(models.Model):
    refill_request = models.ForeignKey(RefillRequest, on_delete=models.CASCADE, related_name='items')
    prescription_item = models.ForeignKey(PrescriptionItem, on_delete=models.CASCADE)
    requested_days = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.prescription_item.medication.name} x {self.requested_days} days"