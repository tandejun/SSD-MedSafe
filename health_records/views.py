from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import MedicalRecord, Prescription
from prescriptions.models import RefillRequest
from .forms import MedicalRecordForm, PrescriptionForm
from django.db.models import OuterRef, Subquery
from django.http import HttpResponse, Http404
from django.shortcuts import get_object_or_404
import os
from health_records.utils import decrypt_file_content
from django.conf import settings
from mimetypes import guess_type
import logging
from django.urls import reverse
from govtech_csg_xcg.securefileupload.decorator import upload_config

logger = logging.getLogger('securefileupload')  # Log to file whenever user upload fails

def extract_user_friendly_message(raw_msg: str) -> str:
    if "extension" in raw_msg or "signature" in raw_msg:
        return "The file type is not allowed or appears tampered. Only certain file types are permitted."
    return "There was an issue validating the file."

@login_required
def upload_medical_record(request):
    if getattr(request, 'block_upload', False):
        raw_error = getattr(request, 'upload_errmsg', 'Unknown error')
        logger.info(f"Upload started for user {request.user.username}")
        logger.warning(f"Upload blocked for user {request.user.username}: {raw_error}")

        return render(request, 'health_records/upload_error.html', {
            'user_friendly_message': extract_user_friendly_message(raw_error),
            'technical_details': raw_error,
            'retry_url': reverse('health_records:upload_medical')
        })

    if request.method == 'POST':
        form = MedicalRecordForm(request.POST, request.FILES)
        if form.is_valid():
            medical_record = form.save(commit=False)
            medical_record.patient = request.user
            medical_record.save()
            logger.info(f"Upload successful for user {request.user}, record ID: {medical_record.id}")
            return redirect('health_records:list_medical')
        else:
            logger.info(f"Upload form invalid for user {request.user}: {form.errors}")
    else:
        form = MedicalRecordForm()

    return render(request, 'health_records/upload_medical.html', {'form': form})

@login_required
@upload_config(whitelist=['application/vnd.ms-excel', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'])
def upload_prescription(request):
    if getattr(request, 'block_upload', False):
        raw_error = getattr(request, 'upload_errmsg', 'Unknown error')
        logger.info(f"Upload started for user {request.user.username}")
        logger.warning(f"Upload blocked for user {request.user.username}: {raw_error}")

        return render(request, 'health_records/upload_error.html', {
            'user_friendly_message': extract_user_friendly_message(raw_error),
            'technical_details': raw_error,
            'retry_url': reverse('health_records:upload_prescription')
        })

    if request.method == 'POST':
        form = PrescriptionForm(request.POST, request.FILES)
        if form.is_valid():
            prescription = form.save(commit=False)
            prescription.patient = request.user
            prescription.save()
            return redirect('health_records:list_prescription')
    else:
        form = PrescriptionForm()
    return render(request, 'health_records/upload_prescription.html', {'form': form})

@login_required
def refill_status(request):
    latest_request = RefillRequest.objects.filter(
        prescription=OuterRef('pk')
    )

    records = Prescription.objects.filter(patient=request.user).annotate(
        refill_status=Subquery(latest_request.values('status')[:1])
    )

    return render(request, 'health_records/refill_status.html', {'records': records})

@login_required
def list_medical_records(request):
    records = MedicalRecord.objects.filter(patient=request.user)
    return render(request, 'health_records/list_medical.html', {'records': records})

@login_required
def decrypt_medical(request, record_id):
    record = get_object_or_404(MedicalRecord, id=record_id, patient=request.user)

    file_path = os.path.join(settings.MEDIA_ROOT, record.file.name)
    if not os.path.exists(file_path):
        raise Http404("File not found")

    decrypted_data = decrypt_file_content(file_path)

    # Guess mime type
    # This is because Python's mime type does not match exactly with what is shown to users
    # application/vnd.ms-excel don't work for Excel .csv files...
    mime_type, _ = guess_type(file_path)
    mime_type = mime_type or 'application/octet-stream'

    response = HttpResponse(decrypted_data, content_type=mime_type)
    response['Content-Disposition'] = f'inline; filename="{os.path.basename(file_path)}"'

    return response

# Seperate decrypt function because the logic is slightly different
# There's no need for the type, prob could have combined this
def decrypt_prescription(request, prescription_id):
    prescription = get_object_or_404(Prescription, id=prescription_id, patient=request.user)

    file_path = os.path.join(settings.MEDIA_ROOT, prescription.file.name)
    if not os.path.exists(file_path):
        raise Http404("File not found")

    decrypted_data = decrypt_file_content(file_path)

    mime_type, _ = guess_type(file_path)
    mime_type = mime_type or 'application/octet-stream'

    response = HttpResponse(decrypted_data, content_type=mime_type)
    response['Content-Disposition'] = f'inline; filename="{os.path.basename(file_path)}"'

    return response

@login_required
def list_prescriptions(request):
    records = Prescription.objects.filter(patient=request.user)
    return render(request, 'health_records/list_prescription.html', {'records': records})