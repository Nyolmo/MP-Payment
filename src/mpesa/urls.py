from django.urls import path
from . import views

urlpatterns = [
    
    path('mpesa/pay/', views.Payment_view, name='payment'),
    path('status/', views.check_payment_status, name='check_status'),
    path('success/', views.payment_success, name='payment_success'),
    path('failed/', views.payment_failed, name='payment_failed'),
    path('mpesa/callback/', views.mpesa_callback, name='mpesa_callback'),
    path('test-callback/', views.test_callback),
    path('test-now/', views.instant_test),
]
