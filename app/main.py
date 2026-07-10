from fastapi import FastAPI
from supabase import create_client, Client
from app.config import settings

app = FastAPI()

supabase: Client = create_client(settings.supabase_url, settings.supabase_key)

@app.get("/")
async def root():
    return {"LOBAO ESTÁ ON E FALA": "ATQ A MELHOR"}


