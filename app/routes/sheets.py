from app.services.sheets import sheets_pdf
from fastapi import FastAPI, APIRouter, status, Depends
from app.utils import deps
from app.schemas.sheets import PDFUploadForm

app = FastAPI()

router = APIRouter(prefix="/sheets", tags=["Sheets-Fuctions"])

@router.post("/s_pdf_f", status_code=status.HTTP_201_CREATED) #sheets_pdf_fuction
async def PDFfuction(fuctionPDF: PDFUploadForm = Depends(), current_user = Depends(deps.get_current_user)):
    
    result = await sheets_pdf.init(fuctionPDF.name_page, fuctionPDF.sheet_id, fuctionPDF.N_colum_p, 
                                   fuctionPDF.N_colum_n, fuctionPDF.V_colum_p, fuctionPDF.V_colum_n, 
                                   fuctionPDF.Linha_p, fuctionPDF.Linha_n, fuctionPDF.file_pdf, current_user)
        # UploadFile -> Recebe e envia arquivos; Class pdf_upload empacota 
        # todos os dados necessário para a função, assim acessá-los fica mais 
        # organizado. :)
    if result == True:
        return {"Função": "Função concluída com sucesso!"}
    elif result == False:
        return {"Função": "Ocorreu um erro inesperado! Contate o suporte: ER_SHPDF01"} #ERRO SHeets PDF 01 (Primeiro erro documentado)