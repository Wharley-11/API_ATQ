from fastapi import APIRouter, HTTPException, status
from app.config import supabase
from app.models.auth import UserRegisterSchema, UserLoginSchema

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(user_data: UserRegisterSchema):
    try:
        # Supabase cria o usuário e dispara e-mail de confirmação
        response = supabase.auth.sign_up({
            "email": user_data.email,
            "password": user_data.password,
        })
        return {"message": "Usuário registrado com sucesso!", "user": response.user}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail=f"Erro ao cadastrar usuário: {str(e)}"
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