from django.urls import path
from . import views

app_name = 'bookings'

urlpatterns = [
    path('book/<int:provider_id>/', views.booking_create, name='create'),
    path('from-estimate/<int:estimate_id>/', views.booking_from_estimate, name='from_estimate'),
    path('customer/', views.customer_bookings_list, name='customer_list'),
    path('provider/', views.provider_bookings_list, name='provider_list'),
    path('<int:pk>/', views.booking_detail, name='detail'),
    path('<int:pk>/accept/', views.booking_accept, name='accept'),
    path('<int:pk>/reject/', views.booking_reject, name='reject'),
    path('<int:pk>/start/', views.booking_start, name='start'),
    path('<int:pk>/complete/', views.booking_complete, name='complete'),
    path('<int:pk>/reschedule/', views.booking_reschedule, name='reschedule'),
    path('<int:pk>/cancel/', views.booking_cancel, name='cancel'),
    path('<int:pk>/pay/', views.booking_pay, name='pay'),
    path('<int:pk>/receipt/', views.booking_receipt, name='receipt'),
    path('earnings/', views.provider_earnings, name='provider_earnings'),
]
