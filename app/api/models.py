# Pydantic models for request validation
from pydantic import BaseModel

# Model for OTP verification
class OTPVerifyRequest(BaseModel):
    first_name: str
    phone_number: str
    otp: str

# Model for last four digits verification
class LastFourVerifyRequest(BaseModel):
    first_name: str
    last_four: str

# Model for wallet actions (top-up)
class WalletAction(BaseModel):
    user_id: str
    amount: float