from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from app.config import settings, templates
from app.routes import auth, sheets, profile, marketplace
from fastapi.staticfiles import StaticFiles


app = FastAPI(
    title="ATQ API",
    description="API ATQ Automation and Comunication",
    version="0.0.1-alpha"
)

app.mount("/static", StaticFiles(directory="app/templates/static"), name="static")

app.include_router(auth.router)
app.include_router(sheets.router)
app.include_router(profile.router)
app.include_router(marketplace.router)

from dotenv import load_dotenv

load_dotenv(override=False)

@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return templates.TemplateResponse(name="index.html", 
                                      request=request, 
                                      context={"title": "ATQ API", "version": "0.0.1-alpha", "debug": settings.debug})


