from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime
import re
from pydantic import field_validator

class Product(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    name: str = Field(index=True)
    description: str

    brand: str = Field(index=True)
    category: str = Field(index=True)

    price: float = Field(gt=0)
    stock: int = Field(ge=0)

    warranty_months: int = Field(ge=0)

    sku: str = Field(unique=True, index=True)
    supplier_id: Optional[int] = Field(
    default=None,
    foreign_key="supplier.id"
)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class ProductCreate(SQLModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=10, max_length=500)

    brand: str
    category: str

    price: float = Field(gt=0)
    stock: int = Field(ge=0)

    warranty_months: int = Field(ge=0)

    sku: str
    supplier_id: Optional[int] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v):
        v = v.strip()

        if not v[0].isupper():
            raise ValueError("Product name must start with a capital letter")

        if not re.match(r"^[A-Za-z0-9\s-]+$", v):
            raise ValueError("Product name cannot contain special characters")

        return v

    @field_validator("brand")
    @classmethod
    def validate_brand(cls, v):
        brands = {
            "hp": "HP",
            "dell": "Dell",
            "lenovo": "Lenovo",
            "apple": "Apple",
            "samsung": "Samsung",
            "intel": "Intel",
            "amd": "AMD",
            "corsair": "Corsair",
            "logitech": "Logitech",
            "other": "Other",
        }

        key = v.strip().lower()

        if key not in brands:
            raise ValueError("Invalid brand")

        return brands[key]

    @field_validator("category")
    @classmethod
    def validate_category(cls, v):
        categories = {
            "laptops": "Laptops",
            "monitors": "Monitors",
            "storage": "Storage",
            "processors": "Processors",
            "memory": "Memory",
            "keyboards": "Keyboards",
            "mice": "Mice",
            "accessories": "Accessories",
        }

        key = v.strip().lower()

        if key not in categories:
            raise ValueError("Invalid category")

        return categories[key]

    @field_validator("price")
    @classmethod
    def validate_price(cls, v):
        if round(v, 2) != v:
            raise ValueError("Price must have at most 2 decimal places")

        if v < 100:
            raise ValueError("Price must be at least 100 KSh")

        if v > 500000:
            raise ValueError("Price cannot exceed 500,000 KSh")

        return round(v, 2)

    @field_validator("sku")
    @classmethod
    def validate_sku(cls, v):
        pattern = r"^[A-Z]{3,4}-[A-Z]{2,4}-[0-9]{4}$"

        if not re.match(pattern, v):
            raise ValueError("Invalid SKU format")

        return v

    @field_validator("warranty_months")
    @classmethod
    def validate_warranty(cls, v):
        if v < 0 or v > 36:
            raise ValueError("Warranty must be between 0 and 36 months")

        return v 


class ProductUpdate(SQLModel):
    name: Optional[str] = None
    description: Optional[str] = None
    brand: Optional[str] = None
    category: Optional[str] = None
    price: Optional[float] = None
    stock: Optional[int] = None
    warranty_months: Optional[int] = None
    sku: Optional[str] = None


class StockAdjustment(SQLModel):
    product_id: int
    quantity_to_add: int = Field(gt=0)