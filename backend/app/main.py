from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from . import jobs, legal
from .config import settings
from .db import Base, engine
from .routers import admin, auth, me, notes, ranks, tests


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)  # simple start; switch to Alembic migrations once live
    jobs.start()
    yield


app = FastAPI(title="RBI Revise API", lifespan=lifespan,
              docs_url=None if settings.environment == "production" else "/docs", redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
                   allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    if settings.environment == "production":
        resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return resp


for r in (legal.router, auth.router, me.router, notes.router, tests.router, ranks.router, admin.router):
    app.include_router(r)


@app.get("/health")
def health():
    return {"ok": True}
