from django.urls import path
from . import views

app_name = 'moderation'

urlpatterns = [
    # Customer complaint / profile report filing (US39, US37)
    path('complaint/booking/<int:booking_id>/', views.file_booking_complaint, name='file_booking_complaint'),
    path('report/provider/<int:provider_id>/', views.report_provider, name='report_provider'),
    path('my-reports/', views.my_reports_list, name='my_reports'),

    # Admin Verification Queue (US35)
    path('admin/verifications/', views.admin_verifications, name='admin_verifications'),
    path('admin/verifications/<int:doc_id>/<str:decision>/', views.admin_verify_decision, name='admin_verify_decision'),

    # Admin Reports, Disputes & Flagged Reviews (US37, US38, US40)
    path('admin/reports/', views.admin_reports_list, name='admin_reports'),
    path('admin/reports/<int:pk>/', views.admin_report_detail, name='admin_report_detail'),
    path('admin/reviews/<int:review_id>/remove/', views.admin_remove_review, name='admin_remove_review'),

    # Admin User Management & Banning (US36, US42)
    path('admin/users/', views.admin_users_list, name='admin_users'),
    path('admin/users/<int:user_id>/ban/', views.admin_toggle_ban, name='admin_toggle_ban'),

    # Admin Announcements (US34)
    path('admin/announcements/', views.admin_announcements, name='admin_announcements'),
    path('admin/announcements/<int:pk>/toggle/', views.admin_toggle_announcement, name='admin_toggle_announcement'),

    # Admin Analytics & Audit Log (US43, US44)
    path('admin/analytics/', views.admin_analytics, name='admin_analytics'),
    path('admin/audit-logs/', views.admin_audit_logs, name='admin_audit_logs'),
]
