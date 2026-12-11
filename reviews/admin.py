from django.contrib import admin
from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'provider', 'customer', 'rating', 'is_flagged', 'is_removed', 'created_at')
    list_filter = ('rating', 'is_flagged', 'is_removed')
    search_fields = ('comment', 'provider__business_name', 'customer__email')
