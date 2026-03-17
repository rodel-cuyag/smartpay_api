
# Import supabase client and dotenv for environment variables
from supabase import create_client, Client
from dotenv import load_dotenv
import os

# --- ENV SETUP ---
# Load environment variables from .env file
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# --- CONNECTION ---
# Get Supabase credentials from environment variables
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Create Supabase client instance
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
