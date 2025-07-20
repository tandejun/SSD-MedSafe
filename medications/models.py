from django.db import models

class Medication(models.Model):
    name = models.CharField(max_length=100, unique=True)
    form = models.CharField(max_length=50)  # Form factor e.g, "Tablet"
    strength = models.CharField(max_length=50)  # Dosage e.g, "500mg"
    available_quantity = models.PositiveIntegerField(default=0)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=20.00, help_text="Price per unit")

    def __str__(self):
        return f"{self.name} {self.strength} ({self.form})"