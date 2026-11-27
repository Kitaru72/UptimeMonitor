from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict, field_validator

FORBIDDEN_LOGINS = {"admin", "root", "support", "api", "moderator", "system"}


class UserCreate(BaseModel):
    username: str = Field(min_length=4, max_length=50)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_login(cls, value: str) -> str:
        if isinstance(value, str):
            for char in value:
                if not ("a" <= char <= "z" or "A" <= char <= "Z" or "0" <= char <= "9"):
                    raise ValueError(
                        "Некорректный логин: в логине содержатся запрещенные символы"
                    )
            return value.lower()
        return value

    @field_validator("username")
    @classmethod
    def has_letters(cls, value: str) -> str:
        for char in value:
            if char.isalpha():
                return value
        raise ValueError("Некорректный логин: в логине должна быть хотя бы одна буква")

    @field_validator("username")
    @classmethod
    def check_forbidden_names(cls, value: str) -> str:
        if value in FORBIDDEN_LOGINS:
            raise ValueError("Этот логин зарезервирован и недоступен")
        return value

    @field_validator("password")
    @classmethod
    def password_validation(cls, value: str) -> str:
        special_chars = "!@#$%^&*_/"
        has_upper = False
        has_lower = False
        has_special_char = False
        has_num = False
        has_unsupported_chars = False
        for char in value:
            if char.isupper():
                has_upper = True
            if char.islower():
                has_lower = True
            if char in special_chars:
                has_special_char = True
            if "0" <= char <= "9":
                has_num = True
            if not ("a" <= char <= "z" or "A" <= char <= "Z" or "0" <= char <= "9" or char in special_chars):
                has_unsupported_chars = True
        if has_unsupported_chars:
            raise ValueError(
                "Ошибка пароля: допустимы только латинские буквы, цифры и символы !@#$%^&*_/"
            )
        if has_num and has_special_char and has_lower and has_upper:
            return value
        raise ValueError(
            "Ошибка пароля: пароль должен включать в себя минимум 1 строчную и заглавную букву, 1 специальный символ и 1 цифру"
        )


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    created_at: datetime


class UserLogin(BaseModel):
    username: str
    password: str

    @field_validator("username")
    @classmethod
    def normalize_login(cls, value: str) -> str:
        return value.lower().strip()
