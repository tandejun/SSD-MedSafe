from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Q, Sum
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.urls import reverse
from django.utils import timezone
from medications.models import Medication
from prescriptions.models import PrescriptionItem, RefillRequest, RefillItem
from health_records.models import Prescription
from accounts.models import User
from accounts.decorators import pharmacist_required
from payments.utils import create_bill_for_refill

import logging

# Follow the same pattern as health_records - simple logger setup
logger = logging.getLogger('inventory_changes')


def parse_frequency(frequency_text):
    """Parse frequency text to determine daily doses"""
    if not frequency_text:
        return 1
        
    frequency = frequency_text.lower().strip()
        
    # Check for specific number patterns first (more specific matches)
    if any(phrase in frequency for phrase in ['three times', '3 times', '3x', 'thrice']):
        return 3
    elif any(phrase in frequency for phrase in ['four times', '4 times', '4x']):
        return 4
    elif any(phrase in frequency for phrase in ['five times', '5 times', '5x']):
        return 5
    elif any(phrase in frequency for phrase in ['six times', '6 times', '6x']):
        return 6
    elif any(phrase in frequency for phrase in ['twice', '2 times', '2x', 'two times']):
        return 2
    elif any(phrase in frequency for phrase in ['once', '1 time', '1x']) or (frequency == 'daily'):
        return 1
        
    # Number extraction as fallback
    import re
    numbers = re.findall(r'\b(\d+)\b', frequency)
    if numbers:
        try:
            return min(int(numbers[0]), 6)  # Cap at 6 times daily for safety
        except ValueError:
            pass
            
    return 1  # Default to once daily


@pharmacist_required
def pharmacist_dashboard(request):
    """Pharmacist main dashboard"""
    # Get pending refill requests count
    pending_refills = RefillRequest.objects.count()
    
    # Get low stock medications (less than 50 units)
    low_stock_medications = Medication.objects.filter(available_quantity__lt=50)
    
    # Get total medications count
    total_medications = Medication.objects.count()
    
    context = {
        'pending_refills': pending_refills,
        'low_stock_count': low_stock_medications.count(),
        'total_medications': total_medications,
        'low_stock_medications': low_stock_medications[:5],  # Show top 5 low stock
    }
    
    return render(request, 'pharmacist/dashboard.html', context)


@pharmacist_required
def inventory_view(request):
    """View and manage medication inventory"""
    search_query = request.GET.get('search', '')
    low_stock_filter = request.GET.get('low_stock')
    out_of_stock_filter = request.GET.get('out_of_stock')
    
    medications = Medication.objects.all()
    
    # Apply search filter
    if search_query:
        medications = medications.filter(
            Q(name__icontains=search_query) |
            Q(form__icontains=search_query) |
            Q(strength__icontains=search_query)
        )
    
    # Apply stock filters
    if low_stock_filter == 'true':
        medications = medications.filter(available_quantity__gt=0, available_quantity__lt=50)
    elif out_of_stock_filter == 'true':
        medications = medications.filter(available_quantity=0)
    
    medications = medications.order_by('name')
    
    context = {
        'medications': medications,
        'search_query': search_query,
        'low_stock_filter': low_stock_filter,
        'out_of_stock_filter': out_of_stock_filter,
    }
    
    return render(request, 'pharmacist/inventory.html', context)


@pharmacist_required
def refill_requests_view(request):
    """View and manage prescription refill requests"""
    status_filter = request.GET.get('status', 'all')
    search_query = request.GET.get('search', '').strip()
    
    # Get all refill requests
    all_requests = RefillRequest.objects.all()
    
    # Apply search filter first
    if search_query:
        all_requests = all_requests.filter(
            Q(patient__first_name__icontains=search_query) |
            Q(patient__last_name__icontains=search_query) |
            Q(patient__username__icontains=search_query) |
            Q(patient__email__icontains=search_query) |
            Q(items__prescription_item__medication__name__icontains=search_query)
        ).distinct()
    
    # Calculate counts for filter buttons (after search applied)
    total_count = all_requests.count()
    pending_count = all_requests.filter(status='pending').count()
    approved_count = all_requests.filter(status='approved').count()
    rejected_count = all_requests.filter(status='rejected').count()
    preparing_count = all_requests.filter(status='preparing').count()
    shipped_count = all_requests.filter(status='shipped').count()
    delivered_count = all_requests.filter(status='delivered').count()
    
    # Apply status filtering for display
    refill_requests = all_requests
    if status_filter == 'pending':
        refill_requests = refill_requests.filter(status='pending')
    elif status_filter == 'approved':
        refill_requests = refill_requests.filter(status='approved')
    elif status_filter == 'rejected':
        refill_requests = refill_requests.filter(status='rejected')
    elif status_filter == 'preparing':
        refill_requests = refill_requests.filter(status='preparing')
    elif status_filter == 'shipped':
        refill_requests = refill_requests.filter(status='shipped')
    elif status_filter == 'delivered':
        refill_requests = refill_requests.filter(status='delivered')
    # 'all' shows everything
    
    refill_requests = refill_requests.order_by('-created_at')
    
    context = {
        'refill_requests': refill_requests,
        'status_filter': status_filter,
        'search_query': search_query,
        'total_count': total_count,
        'pending_count': pending_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'preparing_count': preparing_count,
        'shipped_count': shipped_count,
        'delivered_count': delivered_count,
    }
    
    return render(request, 'pharmacist/refill_requests.html', context)

@pharmacist_required
@require_POST
def update_refill_status(request, refill_id):
    refill_request = get_object_or_404(RefillRequest, id=refill_id)

    action = request.POST.get('action')
    
    if action == 'approve':
        # First, check if we have enough inventory for all items
        insufficient_stock = []
        
        for refill_item in refill_request.items.all():
            medication = refill_item.prescription_item.medication
            
            # Calculate required quantity based on dosage frequency
            daily_doses = parse_frequency(refill_item.prescription_item.frequency)
            required_quantity = refill_item.requested_days * daily_doses
            
            if medication.available_quantity < required_quantity:
                insufficient_stock.append({
                    'medication': medication.name,
                    'required': required_quantity,
                    'available': medication.available_quantity,
                    'days': refill_item.requested_days,
                    'daily_doses': daily_doses
                })
        
        # If insufficient stock, reject the approval
        if insufficient_stock:
            refill_request.status = 'rejected'
            error_details = []
            for item in insufficient_stock:
                error_details.append(
                    f"{item['medication']} (need {item['required']} units for "
                    f"{item['days']} days @ {item['daily_doses']}x daily, have {item['available']})"
                )
            refill_request.rejection_reason = "Insufficient stock for: " + ", ".join(error_details)
            refill_request.save()
            
            messages.error(request, f"Refill rejected due to insufficient stock: {', '.join(error_details)}")
            return JsonResponse({'success': False, 'error': f"Insufficient stock for: {', '.join([item['medication'] for item in insufficient_stock])}"})
        
        # Sufficient stock - proceed with approval and deduct inventory
        for refill_item in refill_request.items.all():
            medication = refill_item.prescription_item.medication
            
            # Calculate daily doses and deduct quantity
            daily_doses = parse_frequency(refill_item.prescription_item.frequency)
            deduct_quantity = refill_item.requested_days * daily_doses
            
            # Store previous stock for logging
            previous_stock = medication.available_quantity
            
            # DEDUCT FROM INVENTORY
            medication.available_quantity -= deduct_quantity
            medication.save()
            
            # LOG THE INVENTORY DEDUCTION (following health_records pattern)
            logger.info(f"INVENTORY DEDUCTION - Medication: {medication.name} ({medication.id}) | "
                       f"User: {request.user.username} ({request.user.id}) | "
                       f"Previous: {previous_stock} | New: {medication.available_quantity} | "
                       f"Deducted: -{deduct_quantity} | Reason: Refill approval #{refill_request.id} | "
                       f"Patient: {refill_request.patient.username} | Days: {refill_item.requested_days}")
        
        
        refill_request.status = 'approved'
        refill_request.rejection_reason = ''  # clear reason on approval
        # RECORD WHO APPROVED IT AND WHEN
        refill_request.decision_by = request.user
        refill_request.decision_date = timezone.now()
        refill_request.save()
        
        # Automatically create a bill for the approved refill
        try:
            bill = create_bill_for_refill(refill_request)
            messages.success(
                request, 
                f"Refill request approved, inventory updated, and bill {bill.bill_number} created for ${bill.total_amount}!"
            )
        except Exception as e:
            messages.warning(
                request,
                f"Refill request approved and inventory updated, but failed to create bill: {str(e)}"
            )
        
    elif action == 'reject':
        rejection_reason = request.POST.get('rejection_reason', '').strip()
        refill_request.status = 'rejected'
        refill_request.rejection_reason = rejection_reason
        # RECORD WHO REJECTED IT AND WHEN
        refill_request.decision_by = request.user
        refill_request.decision_date = timezone.now()
        refill_request.save()
        messages.success(request, "Refill request rejected.")
        
    else:
        return JsonResponse({'success': False, 'error': 'Invalid action'})

    return JsonResponse({'success': True, 'new_status': refill_request.status})


@pharmacist_required
def refill_request_detail(request, request_id):
    """View details of a specific refill request"""
    refill_request = get_object_or_404(RefillRequest, id=request_id)
    
    # Calculate units needed for each item
    items_with_calculations = []
    for item in refill_request.items.all():
        daily_doses = parse_frequency(item.prescription_item.frequency)
        units_needed = item.requested_days * daily_doses
        
        items_with_calculations.append({
            'item': item,
            'daily_doses': daily_doses,
            'units_needed': units_needed,
            'has_sufficient_stock': item.prescription_item.medication.available_quantity >= units_needed
        })
    
    context = {
        'refill_request': refill_request,
        'items_with_calculations': items_with_calculations,
    }
    
    return render(request, 'pharmacist/refill_request_detail.html', context)

@pharmacist_required
def prescription_detail(request, prescription_id):
    """View details of a specific refill request"""
    prescription_detail = get_object_or_404(Prescription, id=prescription_id)
    # items = prescription.items.all()
    
    context = {
        'prescription_detail': prescription_detail,
    }
    
    return render(request, 'pharmacist/prescription_detail.html', context)

@pharmacist_required
@require_POST
def update_prescription_status(request, prescription_id):
    prescription = get_object_or_404(Prescription, id=prescription_id)
    new_status = request.POST.get('status')

    if new_status in dict(Prescription.STATUS_CHOICES):  # validate
        prescription.status = new_status
        prescription.save()
        messages.success(request, f"Prescription status updated to {new_status}.")
    else:   
        messages.error(request, "Invalid status value.")

    return redirect('pharmacist:prescription_detail', prescription_id=prescription.id)


@pharmacist_required
@require_POST
def update_inventory(request, medication_id):
    """Update medication inventory quantity via AJAX"""
    medication = get_object_or_404(Medication, id=medication_id)
    
    try:
        new_quantity = int(request.POST.get('quantity', 0))
        if new_quantity < 0:
            return JsonResponse({'success': False, 'error': 'Quantity cannot be negative'})
        
        # Store previous quantity for logging (following health_records pattern)
        previous_quantity = medication.available_quantity
        quantity_change = new_quantity - previous_quantity
        
        medication.available_quantity = new_quantity
        medication.save()
        
        # LOG THE INVENTORY CHANGE (following health_records pattern)
        logger.info(f"INVENTORY UPDATE - Medication: {medication.name} ({medication.id}) | "
                   f"User: {request.user.username} ({request.user.id}) | "
                   f"Previous: {previous_quantity} | New: {new_quantity} | "
                   f"Change: {quantity_change:+d} | Reason: Manual update via dashboard")
        
        return JsonResponse({
            'success': True, 
            'new_quantity': new_quantity,
            'message': f'Updated {medication.name} quantity to {new_quantity}'
        })
    except ValueError:
        logger.warning(f"INVENTORY UPDATE FAILED - Invalid quantity for {medication.name} by {request.user.username}: Invalid value")
        return JsonResponse({'success': False, 'error': 'Invalid quantity value'})
    except Exception as e:
        logger.error(f"INVENTORY UPDATE ERROR - {medication.name} by {request.user.username}: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)})


@pharmacist_required
def add_medication(request):
    """Add new medication to inventory"""
    if request.method == 'POST':
        name = request.POST.get('name')
        form = request.POST.get('form')
        strength = request.POST.get('strength')
        quantity = request.POST.get('quantity', 0)
        unit_price = request.POST.get('unit_price')
        
        try:
            initial_quantity = int(quantity)
            price = float(unit_price) if unit_price else 0.0
            
            medication = Medication.objects.create(
                name=name,
                form=form,
                strength=strength,
                available_quantity=initial_quantity,
                price=price
            )
            
            # LOG THE NEW MEDICATION ADDITION (following health_records pattern)
            logger.info(f"NEW MEDICATION ADDED - Name: {medication.name} ({medication.id}) | "
                       f"Form: {form} | Strength: {strength} | "
                       f"Initial Quantity: {initial_quantity} | Unit Price: ${price:.2f} | "
                       f"User: {request.user.username} ({request.user.id})")
            
            messages.success(request, f'Successfully added {medication.name} to inventory')
            return redirect('pharmacist:inventory')
        except ValueError as e:
            logger.error(f"MEDICATION ADD FAILED - Name: {name} by {request.user.username}: Invalid data format - {str(e)}")
            messages.error(request, 'Invalid quantity or price format. Please enter valid numbers.')
        except Exception as e:
            logger.error(f"MEDICATION ADD FAILED - Name: {name} by {request.user.username}: {str(e)}")
            messages.error(request, f'Error adding medication: {str(e)}')
    
    return render(request, 'pharmacist/add_medication.html')


@pharmacist_required
def prescriptions_view(request):
    """View all prescriptions that need to be fulfilled"""
    status_filter = request.GET.get('status', 'all')
    
    # Get all prescriptions for counts
    all_prescriptions = Prescription.objects.all()
    
    # Calculate counts for filter buttons
    total_count = all_prescriptions.count()
    pending_count = all_prescriptions.filter(status='pending').count()
    delivered_count = all_prescriptions.filter(status='delivered').count()
    shipped_count = all_prescriptions.filter(status='shipped').count()
    cancelled_count = all_prescriptions.filter(status='cancelled').count()
    
    # Apply status filtering for display
    prescriptions = all_prescriptions
    if status_filter == 'pending':
        prescriptions = prescriptions.filter(status='pending')
    elif status_filter == 'delivered':
        prescriptions = prescriptions.filter(status='delivered')
    elif status_filter == 'shipped':
        prescriptions = prescriptions.filter(status='shipped')
    elif status_filter == 'cancelled':
        prescriptions = prescriptions.filter(status='cancelled')
    # 'all' shows everything
    
    prescriptions = prescriptions.order_by('-uploaded_at')
    
    context = {
        'prescriptions': prescriptions,
        'status_filter': status_filter,
        'total_count': total_count,
        'pending_count': pending_count,
        'delivered_count': delivered_count,
        'shipped_count': shipped_count,
        'cancelled_count': cancelled_count,
    }
    
    return render(request, 'pharmacist/prescriptions.html', context)
