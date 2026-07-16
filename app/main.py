from fastapi import FastAPI
from supabase import create_client, Client
from app.config import settings
from app.routes import auth, sheets
import os

app = FastAPI(
    title="ATQ API",
    description="API ATQ Automation",
    version="0.0.1-alpha"
)

app.include_router(auth.router)
app.include_router(sheets.router)

from dotenv import load_dotenv

load_dotenv(override=False)

@app.get("/")
async def root():
    return {"status": "API online"}


