from django.core.management.base import BaseCommand
from django.db import transaction
from payments.models import Bill
from medications.models import Medication


class Command(BaseCommand):
    help = 'Recalculate all pending bills based on current medication prices'

    def add_arguments(self, parser):
        parser.add_argument(
            '--bill-id',
            type=int,
            help='Recalculate specific bill by ID',
        )

    def handle(self, *args, **options):
        bill_id = options.get('bill_id')
        
        if bill_id:
            try:
                bill = Bill.objects.get(id=bill_id)
                bills = [bill]
                self.stdout.write(f'Recalculating bill {bill.bill_number}...')
            except Bill.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'Bill with ID {bill_id} not found'))
                return
        else:
            bills = Bill.objects.filter(status='pending')
            self.stdout.write(f'Recalculating {bills.count()} pending bills...')
        
        updated_count = 0
        
        for bill in bills:
            old_total = bill.total_amount
            
            with transaction.atomic():
                new_total = 0
                
                # Recalculate each bill item
                for item in bill.items.all():
                    # Find medication by name
                    med_name = item.medication_name.split(' ')[0]
                    medication = Medication.objects.filter(name__icontains=med_name).first()
                    
                    if medication:
                        # Update with current medication price
                        item.unit_price = medication.price
                        item.total_price = item.quantity * medication.price
                        item.save()
                        new_total += item.total_price
                
                if new_total != old_total:
                    bill.total_amount = new_total
                    bill.save()
                    self.stdout.write(f'[SUCCESS] Updated bill {bill.bill_number} from ${old_total} to ${new_total}')
                    updated_count += 1
                else:
                    self.stdout.write(f'[INFO] No changes needed for bill {bill.bill_number}')
        
        self.stdout.write(self.style.SUCCESS(f'[COMPLETE] Updated {updated_count} bills'))
