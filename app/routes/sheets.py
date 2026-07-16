from app.utils.deps import authentication
from app.services.sheets import sheets_pdf
from fastapi import FastAPI, APIRouter, HTTPException, status, UploadFile, File, Form, Depends
from pydantic import BaseModel
from app.utils import deps
from app.config import supabase

# "class select_fuction(BaseModel)" servirá para direcionar a qual função o usuário irá usar em /services/sheets/...; Quais informações esperar?
app = FastAPI()

class pdf_upload:
    def __init__(
            self, name_page: str = Form(...), 
            sheet_id: str = Form(...), 
            file_pdf: UploadFile = File(...), 
            N_colum_p: str = Form(...),
            V_colum_p: str = Form(...),
            N_colum_n: str = Form(...),
            V_colum_n: str = Form(...),
            Linha_p: int = Form(...),
            Linha_n: int = Form(...)):
        self.name_page = name_page
        self.sheet_id = sheet_id
        self.file_pdf = file_pdf
        self.N_colum_p = N_colum_p
        self.V_colum_p = V_colum_p
        self.N_colum_n = N_colum_n
        self.V_colum_n = V_colum_n
        self.Linha_p = Linha_p
        self.Linha_n = Linha_n

router = APIRouter(prefix="/sheets", tags=["Sheets-Fuctions"])

@router.post("/s_pdf_f", status_code=status.HTTP_201_CREATED) #sheets_pdf_fuction
async def PDFfuction(fuctionPDF: pdf_upload = Depends(), current_user = Depends(deps.get_current_user)):
    result = await sheets_pdf.init(fuctionPDF.name_page, fuctionPDF.sheet_id, fuctionPDF.N_colum_p, fuctionPDF.N_colum_n, fuctionPDF.V_colum_p, fuctionPDF.V_colum_n, fuctionPDF.Linha_p, fuctionPDF.Linha_n, fuctionPDF.file_pdf, current_user)
        # UploadFile -> Recebe e envia arquivos; Class pdf_upload empacota 
        # todos os dados necessário para a função, assim acessá-los fica mais 
        # organizado. :)
    if result == True:
        return {"Função": "Função concluída com sucesso!"}
    elif result == False:
        return {"Função": "Ocorreu um erro inesperado! Contate o suporte: ER_SHPDF01"} #ERRO SHeets PDF 01 (Primeiro erro documentado)