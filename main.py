from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from sqlmodel import Session, select, SQLModel

from sqlalchemy.exc import IntegrityError

from typing import List, Optional
from datetime import datetime
import logging

from database.session import engine, get_session
from models.product import (
    Product,
    ProductCreate,
    ProductUpdate,
    StockAdjustment,
)
from models.supplier import Supplier, SupplierCreate


# ============================================================
# FASTAPI APP
# ============================================================

app = FastAPI(
    title="TechVault Inventory API",
    version="1.0.0"
)


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================
# CREATE DATABASE TABLES
# ============================================================

@app.on_event("startup")
def on_startup():
    SQLModel.metadata.create_all(engine)


# ============================================================
# GLOBAL EXCEPTION HANDLERS
# ============================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.warning(f"HTTP Exception: {exc.detail}")

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "status_code": exc.status_code,
            "message": exc.detail,
            "path": request.url.path,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []

    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })

    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "status_code": 422,
            "message": "Validation error",
            "errors": errors,
            "path": request.url.path,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    logger.error(f"Integrity error: {exc}")

    return JSONResponse(
        status_code=409,
        content={
            "success": False,
            "status_code": 409,
            "message": "Duplicate SKU or database constraint violation",
            "path": request.url.path,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}")

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "status_code": 500,
            "message": "An internal server error occurred",
            "path": request.url.path,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


# ============================================================
# ROOT ENDPOINT
# ============================================================

@app.get("/")
def root():
    return {
        "message": "TechVault Inventory API is running"
    }
# ============================================================
# CREATE SUPPLIER
# ============================================================

@app.post("/suppliers", response_model=Supplier, status_code=201)
def create_supplier(
    supplier: SupplierCreate,
    session: Session = Depends(get_session)
):
    db_supplier = Supplier(**supplier.model_dump())

    session.add(db_supplier)
    session.commit()
    session.refresh(db_supplier)

    return db_supplier


# ============================================================
# LIST SUPPLIERS
# ============================================================

@app.get("/suppliers", response_model=List[Supplier])
def list_suppliers(
    session: Session = Depends(get_session)
):
    return session.exec(select(Supplier)).all()

# ============================================================
# CREATE PRODUCT
# ============================================================

@app.post("/products", response_model=Product, status_code=201)
def create_product(
    product: ProductCreate,
    session: Session = Depends(get_session)
):
    existing = session.exec(
        select(Product).where(Product.sku == product.sku)
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="SKU already exists"
        )

    print("ProductCreate:", product.model_dump())

    db_product = Product(**product.model_dump())

    print("Product object:", db_product)

    session.add(db_product)
    session.commit()
    session.refresh(db_product)

    return db_product
   

    # IMPORTANT: reload from database so ID is generated
    session.refresh(db_product)

    return db_product


# ============================================================
# LIST PRODUCTS
# ============================================================

@app.get("/products", response_model=List[Product])
def list_products(
    skip: int = 0,
    limit: int = 10,
    category: Optional[str] = None,
    brand: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    in_stock: Optional[bool] = None,
    session: Session = Depends(get_session)
):
    query = select(Product)

    if category:
        query = query.where(Product.category == category)

    if brand:
        query = query.where(Product.brand == brand)

    if min_price is not None:
        query = query.where(Product.price >= min_price)

    if max_price is not None:
        query = query.where(Product.price <= max_price)

    if in_stock is not None:
        if in_stock:
            query = query.where(Product.stock > 0)
        else:
            query = query.where(Product.stock == 0)

    products = session.exec(
        query.offset(skip).limit(limit)
    ).all()

    return products


# ============================================================
# SEARCH PRODUCTS
# ============================================================

@app.get("/products/search", response_model=List[Product])
def search_products(
    q: str,
    session: Session = Depends(get_session)
):
    query = select(Product).where(
        (Product.name.contains(q)) |
        (Product.description.contains(q)) |
        (Product.brand.contains(q))
    )

    return session.exec(query).all()
# ============================================================
# BULK UPDATE PRICES
# ============================================================

@app.patch("/products/bulk-update")
def bulk_update_price(
    category: str,
    discount_percent: float,
    session: Session = Depends(get_session)
):
    # Validate discount percentage
    if discount_percent <= 0 or discount_percent > 100:
        raise HTTPException(
            status_code=400,
            detail="Discount percent must be between 0 and 100"
        )

    # Find products in the category
    products = session.exec(
        select(Product).where(Product.category == category)
    ).all()

    if not products:
        raise HTTPException(
            status_code=404,
            detail="No products found in this category"
        )

    updated = 0

    for product in products:
        new_price = product.price * (1 - discount_percent / 100)

        if new_price < 100:
            new_price = 100

        product.price = round(new_price, 2)
        updated += 1

    session.commit()

    return {
        "message": "Bulk update completed successfully",
        "updated_products": updated,
        "discount_percent": discount_percent
    }

@app.patch("/products/adjust-stock")
def adjust_stock(
    adjustments: List[StockAdjustment],
    session: Session = Depends(get_session)
):
    success = []
    failed = []

    for adjustment in adjustments:
        product = session.get(Product, adjustment.product_id)

        if not product:
            failed.append({
                "product_id": adjustment.product_id,
                "reason": "Product not found"
            })
            continue

        new_stock = product.stock + adjustment.quantity_to_add

        if new_stock > 5000:
            failed.append({
                "product_id": adjustment.product_id,
                "reason": "Stock cannot exceed 5000"
            })
            continue

        product.stock = new_stock
        success.append({
            "product_id": product.id,
            "new_stock": new_stock
        })

    session.commit()

    return {
        "successful_updates": success,
        "failed_updates": failed
    }

# ============================================================
# GET PRODUCT BY ID
# ============================================================

@app.get("/products/{product_id}", response_model=Product)
def get_product(
    product_id: int,
    session: Session = Depends(get_session)
):
    product = session.get(Product, product_id)

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return product
# ============================================================
# GET PRODUCT BY ID
# ============================================================

@app.get("/products/{product_id}", response_model=Product)
def get_product(
    product_id: int,
    session: Session = Depends(get_session)
):
    product = session.get(Product, product_id)

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return product


# ============================================================
# UPDATE PRODUCT
# ============================================================

@app.patch("/products/{product_id}", response_model=Product)
def update_product(
    product_id: int,
    product_update: ProductUpdate,
    session: Session = Depends(get_session)
):
    product = session.get(Product, product_id)

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    update_data = product_update.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(product, key, value)

    product.updated_at = datetime.utcnow()

    session.add(product)
    session.commit()
    session.refresh(product)

    return product


# ============================================================
# DELETE PRODUCT
# ============================================================

@app.delete("/products/{product_id}", status_code=204)
def delete_product(
    product_id: int,
    session: Session = Depends(get_session)
):
    product = session.get(Product, product_id)

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    session.delete(product)
    session.commit()

    return None


