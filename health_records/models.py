import uuid
import os
from django.db import models
from django.conf import settings
from django.utils import timezone
from health_records.utils import encrypt_file_content
from govtech_csg_xcg.securefileupload.validators import xcg_file_validator

# Storing of file into the EC2, not into DB
def encrypted_upload_path(instance, filename):
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}-{instance.record_type}.{ext}"
    return os.path.join('encrypted/', filename)

# Same here, but for prescriptions
def encrypted_prescription_path(instance, filename):
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}-prescription.{ext}"
    return os.path.join('encrypted/', filename)

class EncryptedFileField(models.FileField):
    def pre_save(self, model_instance, add):
        file = super().pre_save(model_instance, add)
        if file and not getattr(model_instance, '_already_encrypted', False):
            file_path = file.path
            with open(file_path, 'rb') as f:   # Open file in binary mode
                encrypted_content = encrypt_file_content(f)
            
            # Overwrite the file with encrypted content
            with open(file_path, 'wb') as f:
                f.write(encrypted_content)

            model_instance._already_encrypted = True
        return file

# Medical records file types
class MedicalRecord(models.Model):
    RECORD_TYPES = [
        ('immunisation', 'Immunisation Records'),
        ('lab_report', 'Lab Reports'),
        ('radiology', 'Radiology Reports'),
        ('screening', 'Health Screenings'),
        ('medical_report', 'Medical Reports'),
        ('diagnosis', 'Diagnosis'),
        ('other', 'Others'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    uploaded_at = models.DateTimeField(default=timezone.now)
    file = EncryptedFileField(upload_to=encrypted_upload_path, validators=[xcg_file_validator])
    record_type = models.CharField(max_length=30, choices=RECORD_TYPES)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.patient.username} - {self.record_type} - {self.uploaded_at.date()}"


class Prescription(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('delivered', 'Delivered'),
        ('shipped', 'Shipped'),
        ('cancelled', 'Cancelled'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    cancel_reason = models.TextField(blank=True, null=True)
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    uploaded_at = models.DateTimeField(default=timezone.now)
    file = EncryptedFileField(upload_to=encrypted_prescription_path)

    def __str__(self):
        return f"{self.patient.username} - Prescription - {self.uploaded_at.date()}"