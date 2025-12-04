
from django.shortcuts import render
from .forms import PaymentForm
from dotenv import load_dotenv
import os

#Loading environment variables
load_dotenv()

#retrieving variables from the .env file
CONSUMER_KEY = os.getenv("CONSUMER_KEY")
CONSUMER_SECRET = os.getenv("CONSUMER_SECRET")
MPESA_PASSKEY = os.getenv("MPESA_PASSKEY")

#Generating Mpesa access Token



def Payment_view(request):
    return render(request, 'mpesa/payment_form.html')
