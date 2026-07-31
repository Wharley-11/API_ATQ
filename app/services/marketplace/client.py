from app.config import supabase, supabase_admin
from postgrest.exceptions import APIError
from fastapi import HTTPException, status

# Modelo que penso usar de feed:
def get_product(page, limit, category):
     # Offset p/ paginação
    start = (page - 1)*limit
    end = start + limit - 1

    # Consulta supabase
    query = supabase.table("product").select("*")

    # Filtro
    if category:
        query = query.eq("category", category)

    # Ordenar pelo mais recente e aplica faixa de registros (range)
    response = query.order("created_at", desc=True).range(start, end).execute()

    if response.data is None:
        raise HTTPException(status_code=500, detail="Erro ao buscar produtos")

    return(response.data)

def product_id(id):
    # Pegar a lista de informações de "product" em um id fornecido pela rota
    product = supabase.table("product").select("*").eq("id", id).execute()

    try:
        response = supabase_admin.table("product").select(product).eq("id", id).execute()
    except APIError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Erro no banco de dado: {e}")
    if not response.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
           detail="Usuário não encontrado."
        )
    return(product.data)

def cart(current_user):
    user_id = current_user.id
    data_cart = (
        supabase.table("cart").select("id, product(id, name, price, image_url), amount").eq("user_id", user_id).execute()
    )

    if data_cart.data is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao buscar itens do carrinho."
        )

    return(data_cart.data)

def additem_cart(id, current_user):
    user_id = current_user.id

    try:
        user = supabase.table("profiles").select("role").eq("id", user_id).single().execute()
    except APIError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Perfil de usuário não encontrado no banco de dados. {e}"
        )

    role = user.data["role"]

    if role < 2:
        raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="ACESSO NEGADO: Usuário não contém os privilégios requeridos"
            )

    try:
        product = supabase.table("product").select("*").eq("id", id).execute()
        supabase.table("cart").insert(product).eq("user_id", user_id).execute()
        sucess = True
    except APIError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Error: {e}"
        )    

    return(sucess)

def shipping():
    # Fazer a integração com uma API de cálculo de fretes
    # Correios: https://www.correios.com.br/atendimento/developers/manuais/correioswebservice#title-3
    return()

def cupom(cod):
    #supabase procura na coluna cupom, por "cod", retorna True or False
    return() #retorna result

