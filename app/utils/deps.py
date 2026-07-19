from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from google.oauth2.service_account import Credentials
from postgrest.exceptions import APIError
from app.config import supabase, supabase_admin
from app.config import settings
from datetime import datetime
import google.auth


security = HTTPBearer()

scopes = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/forms.body",
    "https://www.googleapis.com/auth/forms.responses.readonly"
]

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        # O próprio SDK do Supabase valida o JWT localmente ou batendo na API deles
        supabase.postgrest.auth(token)
        user_response = supabase.auth.get_user(token)
        return user_response.user.id
    except Exception as e:
        print(f"Erro real no get_current_user: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
# Para proteger rotas, você pode usar o Depends(get_current_user) nos endpoints que requerem autenticação.

def authentication(current_user, fuction):
    user_id = current_user.id

    try:
        response = supabase.table("profiles").select("role").eq("id", user_id).single().execute()
    except APIError as e:
        raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Perfil de usuário não encontrado no banco de dados."
        )
        
    user_role = response.data["role"]

    if user_role < 2:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ACESSO NEGADO: Usuário não contém os privilégios requeridos"
        )
    
    try:
        creds, project =  google.auth.default(scopes=scopes)
        status = "Success"
    except google.auth.exceptions:
        status = "Fail"
    
    # Salvar o log no supabase para manter registros
    
    google_auth_log = {
        "user_id":user_id,
        "status":status,
        "fuction":fuction
    }
    supabase_admin.table("google-auth-log").insert(google_auth_log).execute()
    
    return (creds, user_id)