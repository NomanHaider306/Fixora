from django.urls import path
from . import views

app_name = 'reviews'

urlpatterns = [
    path('create/<int:booking_id>/', views.review_create, name='create'),
    path('<int:pk>/reply/', views.review_reply, name='reply'),
    path('<int:pk>/flag/', views.review_flag, name='flag'),
]
