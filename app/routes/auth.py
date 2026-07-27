from fastapi import APIRouter, HTTPException, status
from app.config import supabase, supabase_admin
from app.schemas.auth import UserRegisterSchema, UserLoginSchema
from postgrest.exceptions import APIError 

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(user_data: UserRegisterSchema):
    try:
        # Supabase cria o usuário e dispara e-mail de confirmação
        response = supabase.auth.sign_up({
            "email": user_data.email,
            "password": user_data.password,
        })
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail=f"Erro ao cadastrar usuário: {str(e)}"
        )
    
    update_profile = {
        "name":user_data.name,
        "username":user_data.username,
        "curso":user_data.curso,
        "birthday":user_data.birthday.isoformat() if user_data.birthday else None
    }

    try:
        response = supabase_admin.table("profiles").update(update_profile).eq("id", user_data).execute()
        return {"message": "Usuário registrado com sucesso!", "user": response.user}
    except APIError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Erro no banco de dado: {e}")
    if not response.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Usuário não encontrado."
        )

@router.post("/login")
def login(user_data: UserLoginSchema):
    try:
        # Autentica e retorna o access_token (JWT) e o refresh_token
        response = supabase.auth.sign_in_with_password({
            "email": user_data.email,
            "password": user_data.password,
        })
        return {
            "access_token": response.session.access_token,
            "refresh_token": response.session.refresh_token,
            "token_type": "bearer"
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="Credenciais inválidas ou erro na autenticação."
        )