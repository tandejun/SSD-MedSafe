from django.contrib import admin
from .models import PrescriptionItem, RefillRequest, RefillItem

@admin.register(PrescriptionItem)
class PrescriptionItemAdmin(admin.ModelAdmin):
    list_display = (
        'prescription',
        'get_medication_name',
        'dosage',
        'route',
        'frequency',
        'duration_days',
    )
    search_fields = ('medication__name',)
    list_filter = ('route',)

    def get_medication_name(self, obj):
        return obj.medication.name
    get_medication_name.short_description = 'Medication'

@admin.register(RefillRequest)
class RefillRequestAdmin(admin.ModelAdmin):
    list_display = ('patient', 'prescription', 'created_at')
    search_fields = ('patient__username',)
    date_hierarchy = 'created_at'

@admin.register(RefillItem)
class RefillItemAdmin(admin.ModelAdmin):
    list_display = (
        'refill_request',
        'get_medication_name',
        'requested_days',
    )

    def get_medication_name(self, obj):
        return obj.prescription_item.medication.name
    get_medication_name.short_description = 'Medication'