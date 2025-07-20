from django.contrib import admin
from django.contrib import admin
from .models import MedicalRecord, Prescription

@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display = ('patient', 'record_type', 'uploaded_at', 'short_description', 'file_link')
    list_filter = ('record_type', 'uploaded_at')
    search_fields = ('patient__username', 'record_type', 'description')
    readonly_fields = ('uploaded_at',)

    def short_description(self, obj):
        return obj.description[:40] + '...' if obj.description and len(obj.description) > 40 else obj.description
    short_description.short_description = 'Description'

    def file_link(self, obj):
        if obj.file:
            return f"<a href='{obj.file.url}' target='_blank'>Download</a>"
        return "No file"
    file_link.short_description = 'File'
    file_link.allow_tags = True  # Works with formatted strings

@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ('patient', 'uploaded_at', 'file_link')
    list_filter = ('uploaded_at',)
    search_fields = ('patient__username',)
    readonly_fields = ('uploaded_at',)

    def file_link(self, obj):
        if obj.file:
            return f"<a href='{obj.file.url}' target='_blank'>Download</a>"
        return "No file"
    file_link.short_description = 'File'
    file_link.allow_tags = True