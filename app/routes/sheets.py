from utils.deps import authentication
from fastapi import APIRouter, HTTPException, status
from app.config import supabase
import gspread
import re
import datetime

ano_atual = datetime.now().year

router = APIRouter(prefix="/sheets", tags=["Sheets-Fuction"])

class initial_stages:
    def sheets_validation():
        creds = authentication()
        return creds
    
    def user_sheets(sheet, name_page):
        try:
            worksheet = sheet.worksheet(name_page)
        except  gspread.exceptions.WorksheetNotFound:
            worksheet = False
            raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Não encontrado."
            )
        return(worksheet)

class extract:
    def extract_dados(reader):
        dados = []
        datas = []
        def extracted_text(texto, cm, tm, font_dict, font_size):
            x = tm[3]
            y = tm[3]

            if texto.strip(): #ignora vazios
                dados.append((texto))
                datas.append((texto))
    
        for page in reader.pages:
            page.extract_text(visitor_text=extracted_text)
        
        return(dados, datas)
    
    def extract_calendar(datas):
        dt_extrated = []
        base_calendar = []

        padrao_data = re.compile(r"\d{2}\s(?:Jan|Fev|Mar|Abr|Mai|Jun|Jul|Ago|Set|Out|Nov|Dez),\s\d{4}")

        for dt_extrated in datas:
            if padrao_data.match(dt_extrated.strip()):
                base_calendar.append(dt_extrated.strip())
    
        indice_data = []
        calendar = []
        for idx, check in enumerate(base_calendar):
            if str(ano_atual) in check:
                calendar.append(check.split(str(ano_atual), 1)[0] + str(ano_atual))
                indice_data.append(idx)
    
        return(indice_data, calendar)