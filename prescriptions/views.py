from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from .models import Prescription, PrescriptionItem, RefillRequest, RefillItem
from .forms import RefillItemForm
from django.forms import formset_factory

@login_required
def create_refill_request(request, prescription_id):
    prescription = get_object_or_404(Prescription, id=prescription_id, patient=request.user)
    items = prescription.items.all()

    RefillFormSet = formset_factory(RefillItemForm, extra=0)

    if request.method == 'POST':

        # This is just to troubleshoot in devleopment setting.
        # Won't be exposed to users
        #print("POST data:", request.POST)
        formset = RefillFormSet(request.POST)
        #print("Formset is valid:", formset.is_valid())
        #print("Form errors:", formset.errors)
        if formset.is_valid():
            #print("Formset is valid")
            refill_request = RefillRequest.objects.create(patient=request.user, prescription=prescription, status='pending')
            for form in formset:
                if form.cleaned_data.get('selected'):
                    item_id = form.cleaned_data['prescription_item_id']
                    requested_days = form.cleaned_data['requested_days']
                    prescription_item = get_object_or_404(PrescriptionItem, id=item_id)
                    RefillItem.objects.create(
                        refill_request=refill_request,
                        prescription_item=prescription_item,
                        requested_days=requested_days
                    )
            return redirect('prescriptions:refill_success')
    else:
        initial_data = []
        for item in items:
            remaining = item.remaining_days()
            if remaining == 0:
                continue  # Skip if no days left

            initial_data.append({
                'prescription_item_id': item.id,
                'medication_name': str(item.medication),
                'dosage': item.dosage,
                'duration_days': remaining,  # Remaining days for medication
            })
        formset = RefillFormSet(initial=initial_data)

    return render(request, 'prescriptions/create_refill.html', {
        'formset': formset,
        'prescription': prescription,
    })

@login_required
def refill_success(request):
    return render(request, 'prescriptions/refill_success.html')

@login_required
def refill_history(request):
    """View all refill requests for the current patient"""
    refill_requests = RefillRequest.objects.filter(
        patient=request.user
    ).order_by('-created_at')
    
    refill_data = []
    for refill_request in refill_requests:
        refill_data.append({
            'refill_request': refill_request,
        })
    
    context = {
        'refill_data': refill_data,
    }
    return render(request, 'prescriptions/refill_history.html', context)