from django.urls import path
from . import views

urlpatterns = [
    
    path('payments/', views.Payment_view, name='payment'),
]
