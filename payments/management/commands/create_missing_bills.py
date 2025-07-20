from django.core.management.base import BaseCommand
from django.utils import timezone
from payments.models import Bill
from prescriptions.models import RefillRequest
from payments.utils import create_bill_for_refill


class Command(BaseCommand):
    help = 'Create bills for approved refill requests that do not have bills yet'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be created without actually creating bills',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        # Get all approved refills that don't have bills
        approved_refills = RefillRequest.objects.filter(status='approved')
        refills_without_bills = []
        
        for refill in approved_refills:
            try:
                # Check if bill already exists
                Bill.objects.get(refill_request=refill)
            except Bill.DoesNotExist:
                refills_without_bills.append(refill)
        
        if not refills_without_bills:
            self.stdout.write(
                self.style.SUCCESS('All approved refills already have bills!')
            )
            return
        
        self.stdout.write(
            f'Found {len(refills_without_bills)} approved refills without bills'
        )
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING('DRY RUN - No bills will be created')
            )
            for refill in refills_without_bills:
                self.stdout.write(
                    f'Would create bill for Refill {refill.id} - Patient: {refill.patient.username}'
                )
            return
        
        # Create bills
        created_count = 0
        failed_count = 0
        
        for refill in refills_without_bills:
            try:
                bill = create_bill_for_refill(refill)
                if bill:
                    created_count += 1
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'Created bill {bill.bill_number} for Refill {refill.id} - Patient: {refill.patient.username}'
                        )
                    )
                else:
                    failed_count += 1
                    self.stdout.write(
                        self.style.ERROR(
                            f'Failed to create bill for Refill {refill.id} - Patient: {refill.patient.username}'
                        )
                    )
            except Exception as e:
                failed_count += 1
                self.stdout.write(
                    self.style.ERROR(
                        f'Error creating bill for Refill {refill.id}: {str(e)}'
                    )
                )
        
        # Summary
        self.stdout.write('\n' + '='*50)
        self.stdout.write(f'SUMMARY:')
        self.stdout.write(f'Bills created: {created_count}')
        self.stdout.write(f'Failed: {failed_count}')
        self.stdout.write(f'Total processed: {len(refills_without_bills)}')
        
        if created_count > 0:
            self.stdout.write(
                self.style.SUCCESS(
                    f'\n✅ Successfully created {created_count} bills!'
                )
            )
            self.stdout.write(
                'Patients can now see outstanding bills in their dashboard.'
            )
