from decimal import Decimal
from django.utils import timezone
from .models import Bill, BillItem
import re

def parse_frequency(frequency_text):
    """Parse frequency text to determine daily doses"""
    if not frequency_text:
        return 1
        
    frequency = frequency_text.lower().strip()
        
    # Check for specific number patterns first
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
    numbers = re.findall(r'\b(\d+)\b', frequency)
    if numbers:
        try:
            return min(int(numbers[0]), 6)  # Cap at 6 times daily for safety
        except ValueError:
            pass
            
    return 1  # Default to once daily

def create_bill_for_refill(refill_request):
    """
    Create a bill when a refill request is approved.
    This function calculates the total cost and creates bill items.
    """
    if refill_request.status != 'approved':
        raise ValueError("Can only create bills for approved refill requests")
    
    # Check if bill already exists
    if hasattr(refill_request, 'bill') and refill_request.bill:
        return refill_request.bill
    
    # Create the bill
    bill = Bill.objects.create(
        patient=refill_request.patient,
        refill_request=refill_request,
        total_amount=Decimal('0.00'),  # Will be calculated below
        status='pending',
        due_date=timezone.now() + timezone.timedelta(days=30)
    )
    
    total_amount = Decimal('0.00')
    
    # Create bill items for each refill item
    for refill_item in refill_request.items.all():
        medication = refill_item.prescription_item.medication
        
        # Calculate quantity needed
        daily_doses = parse_frequency(refill_item.prescription_item.frequency)
        quantity = refill_item.requested_days * daily_doses
        
        # Get unit price (use default if not set)
        unit_price = getattr(medication, 'unit_price', Decimal('10.00'))
        if not unit_price:
            unit_price = Decimal('10.00')
        
        # Calculate total price for this item
        item_total = quantity * unit_price
        total_amount += item_total
        
        # Create description
        description = f"{refill_item.requested_days} days supply, {daily_doses} times daily"
        
        # Create bill item
        BillItem.objects.create(
            bill=bill,
            medication_name=f"{medication.name} {medication.strength} ({medication.form})",
            quantity=quantity,
            unit_price=unit_price,
            total_price=item_total,
            description=description
        )
    
    # Update bill total
    bill.total_amount = total_amount
    bill.save()
    
    return bill
