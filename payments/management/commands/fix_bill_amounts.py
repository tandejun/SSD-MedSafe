from django.core.management.base import BaseCommand
from django.db import transaction
from decimal import Decimal
from payments.models import Bill, BillItem
from medications.models import Medication


class Command(BaseCommand):
    help = 'Fix bill amounts by setting medication prices and recalculating all bills'

    def handle(self, *args, **options):
        self.stdout.write('[START] Fixing bill amounts...')
        
        # Step 1: Set medication prices
        self.stdout.write('\n[STEP 1] Setting medication prices...')
        prices = {
            'Paracetamol': Decimal('10.50'),
            'Amoxicillin': Decimal('25.00'), 
            'Atorvastatin': Decimal('45.00'),
            'Guaifenesin': Decimal('15.75')
        }
        
        updated_meds = 0
        for med in Medication.objects.all():
            if med.name in prices:
                med.price = prices[med.name]
                med.save()
                self.stdout.write(f'  [SUCCESS] {med.name}: ${med.price}')
                updated_meds += 1
            else:
                med.price = Decimal('20.00')
                med.save()
                self.stdout.write(f'  [SUCCESS] {med.name}: ${med.price} (default)')
                updated_meds += 1
        
        self.stdout.write(f'[INFO] Updated {updated_meds} medications')
        
        # Step 2: Fix all bills
        self.stdout.write('\n[STEP 2] Fixing bill amounts...')
        bills = Bill.objects.all()
        fixed_bills = 0
        
        for bill in bills:
            with transaction.atomic():
                total = Decimal('0.00')
                
                # Fix each bill item
                for item in bill.items.all():
                    # Find the medication
                    med_name = item.medication_name.split(' ')[0]  # Get base name
                    try:
                        medication = Medication.objects.filter(name__icontains=med_name).first()
                        if medication:
                            # Calculate price: quantity * medication price
                            unit_price = medication.price
                            total_price = item.quantity * unit_price
                            
                            # Update bill item
                            item.unit_price = unit_price
                            item.total_price = total_price
                            item.save()
                            
                            total += total_price
                            self.stdout.write(f'    [UPDATE] Fixed item: {item.medication_name} - {item.quantity} x ${unit_price} = ${total_price}')
                        else:
                            # Default pricing if medication not found
                            unit_price = Decimal('20.00')
                            total_price = item.quantity * unit_price
                            item.unit_price = unit_price
                            item.total_price = total_price
                            item.save()
                            total += total_price
                            self.stdout.write(f'    [UPDATE] Fixed item (default): {item.medication_name} - {item.quantity} x ${unit_price} = ${total_price}')
                    except Exception as e:
                        self.stdout.write(f'    [ERROR] Error fixing item {item.medication_name}: {e}')
                
                # Update bill total
                bill.total_amount = total
                bill.save()
                
                self.stdout.write(f'  [SUCCESS] Bill {bill.bill_number}: ${total}')
                fixed_bills += 1
        
        # Step 3: Summary
        self.stdout.write('\n' + '='*50)
        self.stdout.write('[COMPLETE] BILL FIX COMPLETE!')
        self.stdout.write(f'[SUMMARY] Fixed {fixed_bills} bills')
        self.stdout.write(f'[SUMMARY] Updated {updated_meds} medication prices')
        
        # Show current status
        pending_bills = Bill.objects.filter(status='pending')
        total_pending = sum(bill.total_amount for bill in pending_bills if bill.total_amount)
        
        self.stdout.write(f'\n[STATUS] CURRENT STATUS:')
        self.stdout.write(f'[INFO] Pending bills: {pending_bills.count()}')
        self.stdout.write(f'[INFO] Total pending amount: ${total_pending}')
        
        # Show bills by patient
        from accounts.models import User
        patients = User.objects.filter(role__name='patient')
        for patient in patients:
            patient_bills = Bill.objects.filter(patient=patient, status='pending')
            if patient_bills.exists():
                patient_total = sum(bill.total_amount for bill in patient_bills if bill.total_amount)
                self.stdout.write(f'[INFO] {patient.username}: {patient_bills.count()} bills, ${patient_total}')
        
        self.stdout.write('\n[INFO] Patients can now see outstanding bills in their dashboard!')
