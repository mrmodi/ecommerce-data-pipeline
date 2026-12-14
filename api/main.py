
import asyncio
import logging

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query

from api.product_service import product_service


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("Starting E-commerce Product API")

    product_service.load_products()

    logger.info(
        "Product source loaded: %s records",
        f"{product_service.get_total_records():,}"
    )

    try:
        yield

    finally:
        product_service.clear_products()

        logger.info(
            "Product API shutdown completed"
        )


app = FastAPI(
    title="E-commerce Product Source API",
    description=(
        "Simulated source API for the "
        "E-commerce Data Engineering Pipeline. "
        "Supports pagination, controlled HTTP "
        "failures and delayed responses."
    ),
    version="1.1.0",
    lifespan=lifespan
)


@app.get("/", tags=["General"])
def root():

    return {
        "service": "E-commerce Product Source API",
        "version": "1.1.0",
        "description": "Raw product data source",
        "documentation": "/docs",
        "health_endpoint": "/health",
        "products_endpoint": "/products",
        "pagination_enabled": True,
        "failure_simulation_enabled": True
    }


@app.get("/health", tags=["General"])
def health_check():

    if not product_service.is_loaded:
        raise HTTPException(
            status_code=503,
            detail="Product dataset is unavailable."
        )

    return {
        "status": "healthy",
        "dataset_loaded": product_service.is_loaded,
        "total_records": (
            product_service.get_total_records()
        )
    }


@app.get("/products", tags=["Products"])
async def get_products(

    page: int = Query(
        default=1,
        ge=1,
        description="Requested page number"
    ),

    limit: int = Query(
        default=1000,
        ge=1,
        le=1000,
        description="Number of records per page"
    ),

    simulate: Literal[
        "none",
        "rate_limit",
        "server_error",
        "unavailable"
    ] = Query(
        default="none",
        description="Controlled HTTP failure simulation"
    ),

    delay_seconds: float = Query(
        default=0,
        ge=0,
        le=30,
        description="Artificial response delay"
    )
):

    # Check source availability

    if not product_service.is_loaded:

        raise HTTPException(
            status_code=503,
            detail="Product dataset is unavailable."
        )

    # Simulate HTTP 429

    if simulate == "rate_limit":

        logger.warning(
            "Simulated rate limit | page=%s",
            page
        )

        raise HTTPException(
            status_code=429,
            detail="Simulated API rate limit exceeded.",
            headers={"Retry-After": "2"}
        )

    # Simulate HTTP 500

    if simulate == "server_error":

        logger.error(
            "Simulated internal server error | page=%s",
            page
        )

        raise HTTPException(
            status_code=500,
            detail="Simulated internal server error."
        )

    # Simulate HTTP 503

    if simulate == "unavailable":

        logger.warning(
            "Simulated service unavailable | page=%s",
            page
        )

        raise HTTPException(
            status_code=503,
            detail="Simulated temporary service outage.",
            headers={"Retry-After": "5"}
        )

    # Validate requested page

    total_pages = product_service.get_total_pages(
        limit
    )

    if page > total_pages:

        raise HTTPException(
            status_code=404,
            detail="Requested page does not exist."
        )

    # Simulate delayed responses

    if delay_seconds > 0:

        logger.info(
            "Simulated response delay | page=%s | delay=%ss",
            page,
            delay_seconds
        )

        await asyncio.sleep(delay_seconds)

    # Retrieve requested page

    response = product_service.get_paginated_products(
        page=page,
        limit=limit
    )

    logger.info(
        "Products served | page=%s/%s | records=%s",
        page,
        response["total_pages"],
        response["returned_records"]
    )

    return response
