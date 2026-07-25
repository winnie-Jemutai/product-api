from sqlmodel import SQLModel, Field
from typing import Optional
from pydantic import field_validator
import re


# ============================================================
# SUPPLIER DATABASE MODEL
# ============================================================

class Supplier(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    name: str = Field(index=True, unique=True)

    contact_person: str

    email: str = Field(unique=True)

    phone: str

    is_active: bool = True


# ============================================================
# SUPPLIER CREATE MODEL
# ============================================================

class SupplierCreate(SQLModel):
    name: str

    contact_person: str

    email: str

    phone: str

    is_active: bool = True

    @field_validator("email")
    @classmethod
    def validate_email(cls, v):
        pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

        if not re.match(pattern, v):
            raise ValueError("Invalid email format")

        return v

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v):
        pattern = r"^\+?[0-9]{10,15}$"

        if not re.match(pattern, v):
            raise ValueError("Invalid phone number")

        return v