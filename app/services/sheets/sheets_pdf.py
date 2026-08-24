from app.utils.deps import get_current_user
from fastapi import APIRouter, HTTPException, status, UploadFile
#from app.config import supabase_admin
from PyPDF2 import PdfReader
from datetime import datetime
import gspread
import re
import io

ano_atual = datetime.now().year

def sheets_validation(current_user):
    fuction = "google sheets"
    creds, user_id = get_current_user(current_user, fuction)
    return (creds, user_id)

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

def user_pdf(pdf):
    try:
        reader = PdfReader(pdf)
        return reader
    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="PDF error")
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Erro desconhecido")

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

def split_pix(dados):
    dd_extrated = []
    for check in dados:
        if "Pix" in check:
            base_data = "Pix" + check.split("Pix", 1)[1] # parte depois de "Pix"
            if base_data.startswith("Pix"):
                dd_extrated.append(check.split("Pix", 1)[1])
        elif "Depósito de vendas" in check:
            base_data = "Depósito de vendas" + check.split("Depósito de vendas", 1)[1] # parte depois de "Depósito de vendas"
            if base_data.startswith("Depósito de vendas"):
                dd_extrated.append(check.split("Depósito de vendas", 1)[1])
    return(dd_extrated)

def split_name_money(dd_extrated, case):    
    dd_value_extrated = (float(re.sub(r"[^\d\.\-+]", "", dd_extrated.split(case, 1)[1][2:].replace(",", "."))))

    dd_name_extrated = (dd_extrated.split(case, 1)[0])

    return(dd_name_extrated, dd_value_extrated)

def date_processing(dd_extrated):
    dd_name_extrated_p = []; dd_value_extrated_p = []; dd_name_extrated_n = []; dd_value_extrated_n = []; ind_name_p = []; ind_name_n = []; ind_value_p = []; ind_value_n = []
    for idx, check in enumerate(dd_extrated):
        if "Recebido" in check or "Enviado" in check or "Pagamento" in check or "Devolvido" in check:
            if "Devolvido" in check:
                case = "Devolvido"
                text = dd_extrated[idx]
                dd_name, dd_value = split_name_money(text, case)
                dd_name_extrated_p.append(dd_name); dd_value_extrated_p.append(dd_value)
                ind_name_p.append(idx)
            
            match check:
                case s if "Recebido" in s:
                    case = "Recebido"
                    text = dd_extrated[idx]
                    nome, valor = split_name_money(text, case)
                    dd_name_extrated_p.append(nome); dd_value_extrated_p.append(valor); ind_name_p.append(idx); ind_value_p.append(idx)
                case s if "Enviado" in s:
                    case = "Enviado"
                    text = dd_extrated[idx]
                    nome, valor = split_name_money(text, case)
                    dd_name_extrated_n.append(nome); dd_value_extrated_n.append(valor); ind_name_n.append(idx); ind_value_n.append(idx)
                case s if "Pagamento" in s:
                    case = "Pagamento"
                    text = dd_extrated[idx]
                    nome, valor = split_name_money(text, case)
                    dd_name_extrated_n.append(nome); dd_value_extrated_n.append(valor); ind_name_n.append(idx); ind_value_n.append(idx)
    return(dd_name_extrated_p, dd_value_extrated_p, dd_name_extrated_n, dd_value_extrated_n, ind_name_p, ind_name_n, ind_value_p, ind_value_n)

def writing_sheet(worksheet, dd_name_extrated_p, dd_value_extrated_p, dd_name_extrated_n, dd_value_extrated_n, ind_name_p, ind_name_n, ind_value_p, ind_value_n, N_colum_p, Linha_p, V_colum_p, N_colum_n, Linha_n, V_colum_n):
    
    def update_column(worksheet, values, col_start, col_end, row_start):
        list_values = [[v] for v in values]
        size_celula = int(row_start) + len(list_values)
        worksheet.update(list_values, f"{col_start}{row_start}:{col_end}{size_celula}")
    
    if len(ind_name_p) == len(ind_value_p) or len(ind_name_n) == len(ind_value_n):
        #entrada

        #Implementação do nome e valor na planilha p/ entradas
        update_column(worksheet, dd_name_extrated_p, N_colum_p, N_colum_p, Linha_p)
        update_column(worksheet, dd_value_extrated_p, V_colum_p, V_colum_p, Linha_p)
        
        #saída

        #Implementação do nome e valor na planilha p/ saídas
        update_column(worksheet, dd_name_extrated_n, N_colum_n, N_colum_n, Linha_n)
        update_column(worksheet, dd_value_extrated_n, V_colum_n, V_colum_n, Linha_n)
        final = True
        return final

async def init(name_page, sheet_id, N_colum_p, N_colum_n, V_colum_p, V_colum_n, Linha_p, Linha_n, file_pdf: UploadFile, current_user):
    print("Tudo está funcionando!")

    creds, user_id = sheets_validation(current_user)
    client = gspread.authorize(creds)

    try:
        sheet = client.open_by_key(sheet_id)
    except gspread.exceptions.SpreadsheetNotFound:
        sheet = False
    except gspread.exceptions.APIError:
        sheet = False

    if sheet == False:
        final = False
        return final

    arq_pdf = await file_pdf.read()
    pdf = io.BytesIO(arq_pdf)

    worksheet = user_sheets(sheet, name_page)   
    reader = user_pdf(pdf)
    dados, datas = extract_dados(reader)
    indice_data, calendar = extract_calendar(datas)
    dd_extrated = split_pix(dados)
    dd_name_extrated_p, dd_value_extrated_p, dd_name_extrated_n, dd_value_extrated_n, ind_name_p, ind_name_n, ind_value_p, ind_value_n = date_processing(dd_extrated)
    final = writing_sheet(worksheet, dd_name_extrated_p, dd_value_extrated_p, dd_name_extrated_n, dd_value_extrated_n, ind_name_p, ind_name_n, ind_value_p, ind_value_n, N_colum_p, Linha_p, V_colum_p, N_colum_n, Linha_n, V_colum_n)
    
    google_sheets_acess = {
        "user_id":user_id,
        "data":datetime.now().isoformat()
    }
    
    #supabase_admin.table("google-sheets-acess").insert(google_sheets_acess).execute()
    return final


    
    

    
