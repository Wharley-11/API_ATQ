from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from google.oauth2.service_account import Credentials
from app.config import supabase
from app.config import Settings
from datetime import datetime

settings = Settings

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
        user_response = supabase.auth.get_user(token)
        return user_response.user
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
# Para proteger rotas, você pode usar o Depends(get_current_user) nos endpoints que requerem autenticação.

def authentication(current_user = Depends(get_current_user)):
    user_id = current_user.id
    response = supabase.table("profiles").select("perk").eq("id", user_id).single().execute()
    
    if not response.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Perfil de usuário não encontrado"
        )
    
    user_perk = response.data["perk"]

    if user_perk < 2:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ACESSO NEGADO: Usuário não contém os privilégios requeridos"
        )
    
    creds = Credentials.from_service_account_info(settings.json_google_key_sheets, scopes=scopes)
    
    # Salvar o log no supabase para manter registros
    
    google_auth_log = {
        "id":user_id,
        "date":datetime.now().isoformat()
    }
    supabase.table("google-auth-log").insert(google_auth_log).execute()
    
    return (creds, user_id)