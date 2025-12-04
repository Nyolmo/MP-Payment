# models.py
from django.db import models

class Transaction(models.Model):
    checkout_id = models.CharField(max_length=100, unique=True)
    phone_number = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    mpesa_code = models.CharField(max_length=50, blank=True, null=True)  # ← NOT unique
    status = models.CharField(
        max_length=20,
        choices=[("Pending", "Pending"), ("Success", "Success"), ("Failed", "Failed")],
        default="Pending"
    )
    timestamp = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['checkout_id']),
            models.Index(fields=['mpesa_code']),
        ]

    def __str__(self):
        return f"{self.mpesa_code or self.checkout_id[:8]} - {self.status}"