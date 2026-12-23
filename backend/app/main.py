"""FastAPI application entry point.

Run (from the backend/ directory):
    uvicorn app.main:app --reload --port 8000
"""
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import STATIC_DIR, settings
from .database import Base, SessionLocal, engine
from .exceptions import ServiceError
from .routers import (
    admin_customers,
    admin_dashboard,
    admin_enquiries,
    admin_inventory,
    admin_orders,
    admin_products,
    auth,
    catalog,
    chat,
    orders,
)
from .seed import seed_database

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Create tables and seed the database on startup when AUTO_SEED is enabled."""
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    if settings.AUTO_SEED:
        db = SessionLocal()
        try:
            result = seed_database(db, include_demo=settings.SEED_DEMO_DATA)
            if result.get("admin_created") or result.get("products"):
                logger.info("Database seeded: %s", result)
        except Exception:  # pragma: no cover - never block startup on seeding
            db.rollback()
            logger.exception("Database seeding failed")
        finally:
            db.close()
    yield


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    version=__version__,
    description=(
        "Automobile Spare Parts Smart Chatbot & Business Management System. "
        "Public catalogue + Hinglish chatbot + order tracking, and a JWT-protected admin API."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time-Ms"] = f"{(time.perf_counter() - start) * 1000:.1f}"
    return response


@app.exception_handler(ServiceError)
async def service_error_handler(_request: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

for _router in (
    auth.router,
    catalog.router,
    chat.router,
    orders.router,
    admin_products.router,
    admin_inventory.router,
    admin_orders.router,
    admin_customers.router,
    admin_enquiries.router,
    admin_dashboard.router,
):
    app.include_router(_router)


@app.get("/", include_in_schema=False)
def root() -> dict:
    return {
        "app": settings.APP_NAME,
        "version": __version__,
        "docs": "/docs",
        "health": "/api/health",
    }
