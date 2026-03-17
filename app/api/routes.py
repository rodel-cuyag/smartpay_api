# FastAPI router for SmartPay API endpoints
from fastapi import APIRouter, HTTPException
from .models import WalletAction, OTPVerifyRequest, LastFourVerifyRequest
from twilio.rest import Client
import os
from .supabase_client import supabase

router = APIRouter()

# Twilio config (use environment variables in production)
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_VERIFY_SID = os.getenv("TWILIO_VERIFY_SID")
twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

# --- SEND OTP ROUTE ---
# Sends an OTP using Twilio Verify API to the user
@router.post("/send_otp")
async def send_otp(phone_number: str):
    try:
        verification = twilio_client.verify.v2.services(TWILIO_VERIFY_SID).verifications.create(
            to=phone_number,
            channel="sms"
        )
        return {"status": verification.status}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# --- OTP VERIFICATION ROUTE ---
# Verifies user by First Name and OTP using Twilio Verify API
@router.post("/verify_otp")
async def verify_otp(data: OTPVerifyRequest):
    # 1. Twilio Verification
    try:
        verification_check = twilio_client.verify.v2.services(TWILIO_VERIFY_SID).verification_checks.create(
            to=data.phone_number,
            code=data.otp
        )
        if verification_check.status != "approved":
            raise HTTPException(status_code=401, detail="OTP incorrect or expired")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
    # 2. Database Retrieval
    try:
        # Fetch user data after successful OTP verification
        query = supabase.table("users").select("*")\
            .ilike("first_name", data.first_name)\
            .eq("contact_number", data.phone_number)\
            .execute()
        if not query.data:
            raise HTTPException(status_code=401, detail="User not found")
        return {"status": "verified", "user": query.data[0]}
    except Exception as e:
        raise HTTPException(status_code=500, detail="Database retrieval failed")

# --- LAST FOUR DIGITS VERIFICATION ROUTE ---
# Verifies user by First Name and last four digits of contact number
@router.post("/verify_last_four")
async def verify_last_four(data: LastFourVerifyRequest):
    query = supabase.table("users").select("*")\
        .ilike("first_name", data.first_name)\
        .execute()
    if not query.data:
        raise HTTPException(status_code=401, detail="User not found")
    user = query.data[0]
    contact_number = user.get("contact_number", "")
    if not contact_number or contact_number[-4:] != data.last_four:
        raise HTTPException(status_code=401, detail="Last four digits do not match")
    return {"status": "verified", "user": user}

# --- WALLET BALANCE ROUTE ---
# Retrieves current balance for the user
@router.get("/wallet/{user_id}")
async def check_balance(user_id: str):
    res = supabase.table("wallets").select("balance").eq("user_id", user_id).single().execute()
    return {"balance": res.data['balance']}

# --- WALLET TOP-UP ROUTE ---
# Adds funds to wallet and logs the transaction
@router.post("/topup")
async def top_up_wallet(data: WalletAction):
    # Find the wallet
    wallet = supabase.table("wallets").select("id", "balance").eq("user_id", data.user_id).single().execute()
    new_total = float(wallet.data['balance']) + data.amount
    # Update balance
    supabase.table("wallets").update({"balance": new_total}).eq("id", wallet.data['id']).execute()
    # Create history record
    supabase.table("transactions").insert({
        "wallet_id": wallet.data['id'],
        "amount": data.amount,
        "transaction_type": "top-up",
        "description": f"Added ₹{data.amount} to wallet"
    }).execute()
    return {"success": True, "new_balance": new_total}

# --- RECENT TRANSACTIONS ROUTE ---
# Returns recent transactions for a user as a table-like string
@router.get("/transactions/{user_id}")
async def get_recent_transactions(user_id: str):
    # Find wallet for user
    wallet = supabase.table("wallets").select("id").eq("user_id", user_id).single().execute()
    if not wallet.data:
        raise HTTPException(status_code=404, detail="Wallet not found")
    wallet_id = wallet.data['id']
    # Get transactions for wallet
    txns = supabase.table("transactions").select("amount", "transaction_type", "description", "created_at")\
        .eq("wallet_id", wallet_id)\
        .order("created_at", desc=True)\
        .execute()
    if not txns.data:
        return {"transactions": "No transactions found."}
    # Build table-like string without header and type, format date
    from datetime import datetime
    rows = []
    for txn in txns.data:
        # Format date to readable string
        try:
            dt = datetime.fromisoformat(str(txn['created_at']).replace('Z', '+00:00'))
            date_str = dt.strftime('%b %d, %Y %I:%M %p')
        except Exception:
            date_str = str(txn['created_at'])
        row = f"₹{txn['amount']} | {txn['description']} | {date_str}"
        rows.append(row)
    table_str = "\n".join(rows)
    return {"transactions": table_str}