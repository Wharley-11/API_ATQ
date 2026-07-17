from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.routes import auth, sheets


app = FastAPI(
    title="ATQ API",
    description="API ATQ Automation",
    version="0.0.1-alpha"
)

templates = Jinja2Templates(directory="app/templates/html")
app.mount("/static", StaticFiles(directory="app/templates/static"), name="static")

app.include_router(auth.router)
app.include_router(sheets.router)

from dotenv import load_dotenv

load_dotenv(override=False)

@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return templates.TemplateResponse(name="index.html", 
                                      request=request, 
                                      context={"title": "ATQ API", "version": "0.0.1-alpha", "debug": settings.debug})


