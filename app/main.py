from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from app.core.config import settings
from app.api.v1.router import api_router

# Rate limiter — keyed by client IP
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[f"{settings.RATE_LIMIT_PER_MINUTE}/minute"],
)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
## OMAHTI E-Commerce REST API

A production-ready e-commerce backend built with **FastAPI** + **PostgreSQL**.

### Features
- **JWT Authentication** — access token (15 min) + refresh token (7 days)
- **Role-Based Access Control** — `user` and `admin` roles
- **Product Catalog** — search, category/price filters, sorting, pagination
- **Shopping Cart** — real-time stock validation
- **Order Management** — checkout, payment simulation, cancellation, status tracking
- **Email Notifications** — Resend HTTP API (with console/debug fallback)
- **Security** — SQLAlchemy ORM (anti SQL injection), Argon2 password hashing, rate limiting, CORS

### Authentication
Use `POST /api/v1/auth/login` to obtain a JWT token, then pass it in the
`Authorization: Bearer <token>` header.
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ── Middleware ────────────────────────────────────────────────────────────────

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Global exception handlers ─────────────────────────────────────────────────

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Return a clean 422 response for Pydantic validation errors."""
    errors = [
        {
            "field": " -> ".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"],
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Validation failed", "errors": errors},
    )


# ── Routes ────────────────────────────────────────────────────────────────────

app.include_router(api_router)


@app.get("/", tags=["Health"], summary="API health check")
async def health_check():
    """Return API status and version."""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"], summary="Detailed health check")
async def detailed_health():
    return {"status": "ok", "version": settings.APP_VERSION}
