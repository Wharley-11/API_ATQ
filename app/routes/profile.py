from fastapi import Request, APIRouter, status, Depends, HTTPException
from fastapi.responses import HTMLResponse
from postgrest.exceptions import APIError   
from app.utils import deps
from app.config import supabase_admin, supabase
from app.main import templates
from app.schemas.profile import Profile_Content

router = APIRouter(prefix="/profile", tags=["User-Profile"])

@router.patch("/update_profile", status_code=status.HTTP_201_CREATED)
def update_perfil (ProfileContainer: Profile_Content = Depends(), current_user = Depends(deps.get_current_user)):
    update_profile = {
        "name":ProfileContainer.name,
        "username":ProfileContainer.username,
        "curso":ProfileContainer.curso,
        "birthday":ProfileContainer.birthday.isoformat() if ProfileContainer.birthday else None
    }
    try:
        response = supabase_admin.table("profiles").update(update_profile).eq("id", current_user).execute()
    except APIError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Erro no banco de dado: {e}")
    if not response.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Usuário não encontrado."
        )
    return HTMLResponse(content="<div class='alert-success'>Perfil atualizado com sucesso!</div>")

@router.get("/user_profile", status_code=status.HTTP_201_CREATED)
def user_profile (request: Request, current_user = Depends(deps.get_current_user)):
    try:
        profile = supabase_admin.table("profiles").select("name, username, curso, birthday").eq("id", current_user).execute()
        profile = profile.data
    except APIError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Erro no banco de dado: {e}")
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Usuário não encontrado."
        )
    return templates.TemplateResponse(request=request, name="perfil.html", context={"user": current_user})