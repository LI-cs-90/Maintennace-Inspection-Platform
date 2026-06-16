from django.contrib import admin
from .models import Profile, Category, Device, InspectionTask, InspectionRecord, FaultReport, AuditLog

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user',)

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')

@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'category', 'location', 'status', 'manager')
    list_filter = ('status', 'category', 'location') # Assuming 'location' is a new status-related filter or a more relevant filter for the new status definition.
    search_fields = ('code', 'name', 'location')
    readonly_fields = ('qr_code',)

@admin.register(InspectionTask)
class InspectionTaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'device', 'inspector', 'scheduled_time', 'status')
    list_filter = ('status', 'scheduled_time')
    search_fields = ('title', 'device__name', 'inspector__username')

@admin.register(InspectionRecord)
class InspectionRecordAdmin(admin.ModelAdmin):
    list_display = ('task', 'inspector', 'inspection_time', 'inspection_status')
    list_filter = ('inspection_time', 'inspection_status')

@admin.register(FaultReport)
class FaultReportAdmin(admin.ModelAdmin):
    list_display = ('device', 'reporter', 'level', 'status', 'created_at')
    list_filter = ('level', 'status', 'created_at')
    search_fields = ('device__name', 'description')

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'action', 'timestamp')
    list_filter = ('timestamp', 'user')
    readonly_fields = ('user', 'action', 'timestamp')
