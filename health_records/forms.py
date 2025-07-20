from django import forms
from .models import MedicalRecord, Prescription

class MedicalRecordForm(forms.ModelForm):
    class Meta:
        model = MedicalRecord
        fields = ['file', 'record_type', 'description']

class PrescriptionForm(forms.ModelForm):
    class Meta:
        model = Prescription
        fields = ['file']