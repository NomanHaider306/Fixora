from django.contrib import admin
from .models import Report, AdminAuditLog


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ('id', 'report_type', 'subject', 'reporter', 'status', 'created_at')
    list_filter = ('report_type', 'status')


@admin.register(AdminAuditLog)
class AdminAuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'admin_user', 'action', 'target_type', 'target_id')
    list_filter = ('action', 'target_type')
