from fastapi import APIRouter, status, HTTPException, Query, Depends
from app.utils import deps
from app.services.marketplace import client
from app.schemas.marketplace import Product_Content, Cart_Content
from typing import List, Optional

router = APIRouter(prefix="/marketplace", tags=["Marketplace"])

#/products exibe uma paginação catálogo geral.
@router.get("/products", response_model=List[Product_Content], status_code=status.HTTP_200_OK)
def get_product_feed(page: int = Query(1, ge=1, description="Número de página"),
                     limit: int = Query(10, ge=1, le=50, description="Itens por página"),
                     category: Optional[str] = Query(None, description="Filtar por categoria")):
    return client.get_product(page, limit, category)

#/product/{id} exibe de um produto especifico (id)
@router.get("/product/{id}", status_code=status.HTTP_200_OK)
def product(id):
    return client.product_id(id)

#/cart visualiza o carrinho atual
@router.get("/cart", response_model=List[Cart_Content], status_code=status.HTTP_200_OK)
def cart(current_user = Depends(deps.get_current_user)):
    return client.cart(current_user)

#/cart/items adiciona ou altera os itens no carrinho
@router.post("/cart/items/{id}", status_code=status.HTTP_200_OK)
def addcart(current_user = Depends(deps.get_current_user)):
    result_cart = client.additem_cart(id, current_user)
    return()

#/cart/shipping calcula frete para um CEP
@router.get("cart/shipping", status_code=status.HTTP_200_OK)
def shipping():
    ...

#/cart/cupom página específica para cupons quando aplicavel
@router.get("/cart/cupom/{cod}", status_code=status.HTTP_200_OK)
def cupom(cod):
    ...

#/checkout cria o pedido final e processa pagamento
@router.post("/checkout", status_code=status.HTTP_201_CREATED)
def checkout():
    ...

#/orders permite usuário visualizar o histórico de pedidos; /orders/{id} de um produto específico
@router.get("/orders/", status_code=status.HTTP_200_OK)
def orders():
    ...

@router.get("/orders/{id}", status_code=status.HTTP_200_OK)
def orders_id():
    ...

#/order/{id}/status rastreamento do pedido como também seus status (confirmado/preparando/etc)
@router.get("/order/{id}/status", status_code=status.HTTP_200_OK)
def orders_status():
    ...

#/orders/{id}/return solicita troca ou devolução
@router.post("/orders/{id}/return", status_code=status.HTTP_201_CREATED)
def orders_return():
    ...

#/seller/products GET lista os produtos que estão em venda do lado vendedor
@router.get("/seller/products", status_code=status.HTTP_200_OK)
def seller_list():
    ...

#/seller/products POST cria um novo produto para o catálogo
@router.post("/seller/products", status_code=status.HTTP_201_CREATED)
def seller_create():
    ...

#/seller/onboard/product/{id} editar um produto especifico
@router.patch("/seller/product/{id}", status_code=status.HTTP_200_OK)
def seller_product():
    ...

#/seller/products/{id} deleta um produto já existente para o catálogo
@router.delete("/seller/products/{id}", status_code=status.HTTP_204_NO_CONTENT)
def seller_delete():
    ...

#/seller/orders permite que o usuário vendendor visualize os pedidos pendentes
@router.get("/seller/orders", status_code=status.HTTP_200_OK)
def seller_orders():
    ...