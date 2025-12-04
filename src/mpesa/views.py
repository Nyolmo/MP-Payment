# views.py
import base64
import os
import re
import requests
from datetime import datetime

from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from dotenv import load_dotenv

from .models import Transaction  #

load_dotenv()


CONSUMER_KEY = os.getenv("CONSUMER_KEY")
CONSUMER_SECRET = os.getenv("CONSUMER_SECRET")
MPESA_PASSKEY = os.getenv("MPESA_PASSKEY")
MPESA_SHORTCODE = os.getenv("MPESA_SHORTCODE")
CALLBACK_URL = os.getenv("CALLBACK_URL")  # here...Must be public HTTPS (we use ngrok!) since we are on local host
MPESA_BASE_URL = os.getenv("MPESA_BASE_URL", "https://sandbox.safaricom.co.ke")


def generate_access_token():
    auth_url = f"{MPESA_BASE_URL}/oauth/v1/generate?grant_type=client_credentials"
    credentials = f"{CONSUMER_KEY}:{CONSUMER_SECRET}"
    encoded = base64.b64encode(credentials.encode()).decode()

    headers = {"Authorization": f"Basic {encoded}"}
    try:
        response = requests.get(auth_url, headers=headers, timeout=10)
        response.raise_for_status()
        return response.json()["access_token"]
    except Exception as e:
        print("Token Error:", e)
        raise Exception("Failed to get access token")


def format_phone_number(phone):
    # Remove all non-digits
    phone = re.sub(r"\D", "", phone)  
    if phone.startswith("0"):
        phone = "254" + phone[1:]
    elif phone.startswith("7") or phone.startswith("1"):
        phone = "254" + phone
    elif not phone.startswith("254"):
        raise ValueError("Invalid phone number format")
    if len(phone) != 12:
        raise ValueError("Phone number must be 12 digits (2547...)")
    return phone


def initiate_stk_push(phone, amount):
    try:
        token = generate_access_token()
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        password = base64.b64encode(
            f"{MPESA_SHORTCODE}{MPESA_PASSKEY}{timestamp}".encode()
        ).decode()

        payload = {
            "BusinessShortCode": MPESA_SHORTCODE,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": amount,
            "PartyA": phone,
            "PartyB": MPESA_SHORTCODE,
            "PhoneNumber": phone,
            "CallBackURL": CALLBACK_URL,
            "AccountReference": "MyShop123",
            "TransactionDesc": "Payment via website"
        }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        response = requests.post(
            f"{MPESA_BASE_URL}/mpesa/stkpush/v1/processrequest",
            json=payload,
            headers=headers,
            timeout=30
        )
        response.raise_for_status()
        return response.json()

    except Exception as e:
        return {"error": str(e), "ResponseCode": "1"}


def Payment_view(request):
    errorMessage = None
    successMessage = None
    waiting = False
    checkout_id = None

    if request.method == "POST":
        phone = request.POST.get("phone")
        amount_str = request.POST.get("amount")

        if not phone or not amount_str:
            errorMessage = "Phone number and amount are required."
        else:
            try:
                # Convert & validate amount
                amount = int(float(amount_str))
                if amount < 1:
                    raise ValueError("Amount must be at least 1 KES")

                # Format phone to 2547...
                phone_formatted = format_phone_number(phone)

                # Initiate STK Push
                response = initiate_stk_push(phone_formatted, amount)

                # SUCCESSFUL STK PUSH INITIATED
                if response.get("ResponseCode") == "0":
                    checkout_id = response["CheckoutRequestID"]

                    # Save pending transaction in DB
                    Transaction.objects.update_or_create(
                        checkout_id=checkout_id,
                        defaults={
                            "phone_number": phone_formatted,
                            "amount": amount,
                            "status": "Pending"
                        }
                    )

                    # Show waiting screen with auto-polling
                    waiting = True
                    successMessage = "Payment request sent to your phone!"

                    return render(request, "mpesa/payment_form.html", {
                        "waiting": waiting,
                        "checkout_id": checkout_id,
                        "successMessage": successMessage,
                        "phone": phone,
                        "amount": amount,
                    })

                #if STK Push failed (Safaricom rejected)
                else:
                    errorMessage = (
                        response.get("CustomerMessage")
                        or response.get("errorMessage")
                        or "Unable to send payment request. Try again."
                    )

            except ValueError as e:
                errorMessage = str(e)
            except Exception as e:
                errorMessage = f"Payment error: {str(e)}"

  
    return render(request, "mpesa/payment_form.html", {
        "errorMessage": errorMessage,
        "successMessage": successMessage,
        "waiting": waiting,
        "checkout_id": checkout_id,
        "phone": request.POST.get("phone", ""),
        "amount": request.POST.get("amount", ""),
    })

#callback imports

import json                                       
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone

@csrf_exempt
def mpesa_callback(request):
    if request.method != "POST":
        return JsonResponse({"ResultCode": 1, "ResultDesc": "Invalid method"})

    try:
        
        callback_data = json.loads(request.body)

        stk_callback = callback_data["Body"]["stkCallback"]
        checkout_id = stk_callback["CheckoutRequestID"]
        result_code = int(stk_callback["ResultCode"])

        # Find the pending transaction
        try:
            txn = Transaction.objects.get(checkout_id=checkout_id)
        except Transaction.DoesNotExist:
            return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})  # still acknowledge

        if result_code == 0:  # SUCCESS code!!!!
            items = stk_callback["CallbackMetadata"]["Item"]
            receipt = next((item["Value"] for item in items if item["Name"] == "MpesaReceiptNumber"), None)
            amount = next((item["Value"] for item in items if item["Name"] == "Amount"), txn.amount)
            phone = next((item["Value"] for item in items if item["Name"] == "PhoneNumber"), txn.phone_number)

            txn.mpesa_code = receipt
            txn.amount = amount
            txn.phone_number = phone
            txn.status = "Success"
            txn.updated_at = timezone.now()
            txn.save()

        else:  # FAILED / CANCELLED
            txn.status = "Failed"
            txn.save()

        # Safaricom requires this exact response
        return JsonResponse({
            "ResultCode": 0,
            "ResultDesc": "Accepted"
        })

    except Exception as e:
        print("CALLBACK ERROR:", e)  
        # Still return 200 so Safaricom doesn't retry forever
        return JsonResponse({
            "ResultCode": 0,
            "ResultDesc": "Accepted"
        })

def check_payment_status(request):
    checkout_id = request.GET.get('id')
    if not checkout_id:
        return JsonResponse({"status": "Pending"})

    try:
        txn = Transaction.objects.get(checkout_id=checkout_id)
        return JsonResponse({
            "status": txn.status,
            "receipt": txn.mpesa_code or "",
            "amount": str(txn.amount)
        })
    except Transaction.DoesNotExist:
        return JsonResponse({"status": "Pending"})
    
def payment_success(request):
    receipt = request.GET.get('receipt', 'N/A')
    return render(request, 'mpesa/success.html', {'receipt': receipt})

def payment_failed(request):
    return render(request, 'mpesa/failed.html')


#test func for debugging
def test_callback(request):
    with open("callback.log", "a") as f:
        f.write(f"{datetime.now()}\n{request.body.decode()}\n\n")
    return HttpResponse("Logged")

def instant_test(request):
    response = initiate_stk_push("254729928895", 1)
    return JsonResponse(response)