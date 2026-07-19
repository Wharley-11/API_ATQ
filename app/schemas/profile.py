from fastapi import Form
from datetime import date

class Profile_Content:
    def __init__(self, name: str = Form(...), 
                 username: str = Form(...),
                 curso: str = Form(...),
                 birthday: date = Form(...)):
        self.name = name
        self.username = username
        self.curso = curso
        self.birthday = birthday