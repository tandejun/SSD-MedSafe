from django.contrib import admin
from .models import Bill, BillItem, Payment


class BillItemInline(admin.TabularInline):
    model = BillItem
    extra = 0
    readonly_fields = ('total_price',)
    
    def get_readonly_fields(self, request, obj=None):
        if obj:  # If editing existing bill
            return self.readonly_fields + ('medication_name',)
        return self.readonly_fields


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = ('bill_number', 'patient', 'status', 'total_amount', 'issue_date', 'due_date', 'paid_date')
    list_filter = ('status', 'issue_date', 'due_date')
    search_fields = ('bill_number', 'patient__username', 'patient__first_name', 'patient__last_name')
    readonly_fields = ('bill_number', 'issue_date', 'total_amount')
    inlines = [BillItemInline]
    
    fieldsets = (
        ('Bill Information', {
            'fields': ('bill_number', 'patient', 'refill_request', 'status')
        }),
        ('Dates', {
            'fields': ('issue_date', 'due_date', 'paid_date')
        }),
        ('Amount', {
            'fields': ('total_amount',)
        }),
        ('Notes', {
            'fields': ('notes',),
            'classes': ('collapse',)
        })
    )
    
    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        # Recalculate total when bill is saved
        obj.calculate_total()


@admin.register(BillItem)
class BillItemAdmin(admin.ModelAdmin):
    list_display = ('bill', 'medication_name', 'quantity', 'unit_price', 'total_price')
    list_filter = ('bill__status',)
    search_fields = ('medication_name', 'bill__bill_number')
    readonly_fields = ('total_price',)
    
    def save_model(self, request, obj, form, change):
        # Calculate total_price automatically
        obj.total_price = obj.quantity * obj.unit_price
        super().save_model(request, obj, form, change)
        # Update bill total
        obj.bill.calculate_total()


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'patient', 'bill', 'amount', 'currency', 'status', 'created_at')
    list_filter = ('status', 'currency', 'created_at')
    search_fields = ('patient__username', 'bill__bill_number', 'stripe_payment_intent_id')
    readonly_fields = ('created_at', 'updated_at', 'stripe_payment_intent_id', 'stripe_session_id')
    
    fieldsets = (
        ('Payment Information', {
            'fields': ('patient', 'bill', 'amount', 'currency', 'status')
        }),
        ('Stripe Details', {
            'fields': ('stripe_payment_intent_id', 'stripe_session_id'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )