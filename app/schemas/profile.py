from fastapi import Form
from pydantic import BaseModel
from datetime import date

class Profile_Content(BaseModel):
    def __init__(self, name: str = Form(...), 
                 username: str = Form(...),
                 curso: str = Form(...),
                 birthday: date = Form(...)):
        self.name = name
        self.username = username
        self.curso = curso
        self.birthday = birthday