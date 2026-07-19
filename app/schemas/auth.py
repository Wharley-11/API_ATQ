from pydantic import BaseModel, EmailStr
from datetime import date

class UserRegisterSchema(BaseModel):
    email: EmailStr
    password: str
    name: str
    username: str
    curso: str
    birthday: date

class UserLoginSchema(BaseModel):
    email: EmailStr
    password: str