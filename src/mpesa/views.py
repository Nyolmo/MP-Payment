
import base64, os, requests
from django.shortcuts import render
from .forms import PaymentForm
from dotenv import load_dotenv

#Loading environment variables
load_dotenv()

#retrieving variables from the .env file
CONSUMER_KEY = os.getenv("CONSUMER_KEY")
CONSUMER_SECRET = os.getenv("CONSUMER_SECRET")
MPESA_PASSKEY = os.getenv("MPESA_PASSKEY")

MPESA_SHORTCODE=os.getenv("MPESA_SHORTCODE")
CALLBACK_URL=os.getenv("CALLBACK_URL")
MPESA_BASE_URL=os.getenv("MPESA_BASE_URL")

#Generating Mpesa access Token
def generate_access_token():
    try:
        credentials = f"{CONSUMER_KEY}:{CONSUMER_SECRET}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()

        headers = {
            "Authorization" : f"Basic {encoded_credentials}",
            "Content-Type" : "application/json"
        }

        response = requests.get(
            f"{MPESA_BASE_URL}/oauth/v1/generate?grant_type=client_credentials",
            headers=headers
        ).json()

        if "access_token" in response:
            return response["access_token"]
        else:
            raise Exception("Access Token missing in response")
        
    except requests.RequestException as e:
        raise Exception("Failed to connect to M-Pesa: {str(e)}")


def Payment_view(request):
    return render(request, 'mpesa/payment_form.html')
