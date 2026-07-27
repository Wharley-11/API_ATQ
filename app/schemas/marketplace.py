from typing import Optional
from pydantic import BaseModel

class Product_Content(BaseModel):
    id: str
    name: str
    price: float
    stock: Optional[int] = None
    image_url: Optional[str] = None
    description: Optional[str] = None        

class Cart_Content(BaseModel):
    id: str
    amount: int
    product_id: Product_Content

