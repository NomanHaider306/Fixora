from django.contrib import admin
from .models import Booking, Payment


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'customer', 'provider', 'scheduled_date', 'agreed_price', 'status')
    list_filter = ('status', 'city', 'scheduled_date')
    search_fields = ('title', 'customer__email', 'provider__business_name')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'booking', 'method', 'amount', 'provider_earnings', 'status', 'paid_at')
    list_filter = ('status', 'method')
    search_fields = ('transaction_id', 'customer__email')
