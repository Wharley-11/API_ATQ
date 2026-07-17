from fastapi import Form, File, UploadFile

class PDFUploadForm:
    def __init__(
        self, 
        name_page: str = Form(...), 
        sheet_id: str = Form(...), 
        file_pdf: UploadFile = File(...), 
        N_colum_p: str = Form(...),
        V_colum_p: str = Form(...),
        N_colum_n: str = Form(...),
        V_colum_n: str = Form(...),
        Linha_p: int = Form(...),
        Linha_n: int = Form(...)
    ):
        self.name_page = name_page
        self.sheet_id = sheet_id
        self.file_pdf = file_pdf
        self.N_colum_p = N_colum_p
        self.V_colum_p = V_colum_p
        self.N_colum_n = N_colum_n
        self.V_colum_n = V_colum_n
        self.Linha_p = Linha_p
        self.Linha_n = Linha_n