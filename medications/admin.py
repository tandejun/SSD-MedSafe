from django.contrib import admin
from django.contrib import messages
from .models import Medication

@admin.register(Medication)
class MedicationAdmin(admin.ModelAdmin):
    list_display = ('name', 'form', 'strength', 'price', 'available_quantity')
    search_fields = ('name', 'form', 'strength')
    list_filter = ('form',)
    list_editable = ('price', 'available_quantity')
    actions = ['recalculate_bills_action']
    
    fieldsets = (
        ('Medication Details', {
            'fields': ('name', 'form', 'strength')
        }),
        ('Inventory & Pricing', {
            'fields': ('available_quantity', 'price'),
            'description': 'Manage stock levels and pricing for this medication. Note: Changing prices will NOT automatically update existing bills.'
        })
    )
    
    def save_model(self, request, obj, form, change):
        old_price = None
        if change:  # If editing existing medication
            old_obj = Medication.objects.get(pk=obj.pk)
            old_price = old_obj.price
        
        super().save_model(request, obj, form, change)
        
        # Notify about bill recalculation if price changed
        if change and old_price != obj.price:
            messages.warning(
                request,
                f'Price changed from ${old_price} to ${obj.price}. '
                'Run "python manage.py recalculate_bills" to update existing bills, '
                'or use the "Recalculate Bills" action below.'
            )
    
    def recalculate_bills_action(self, request, queryset):
        """Admin action to recalculate bills for selected medications"""
        from django.core.management import call_command
        from io import StringIO
        import sys
        
        # Capture command output
        old_stdout = sys.stdout
        sys.stdout = captured_output = StringIO()
        
        try:
            call_command('recalculate_bills')
            output = captured_output.getvalue()
            
            # Count updated bills from output
            updated_count = output.count('[SUCCESS]')
            
            messages.success(
                request,
                f'Recalculated bills for current medication prices. {updated_count} bills updated.'
            )
        except Exception as e:
            messages.error(request, f'Error recalculating bills: {str(e)}')
        finally:
            sys.stdout = old_stdout
    
    recalculate_bills_action.short_description = "Recalculate all pending bills with current prices"