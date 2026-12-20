"""App wiring only: lifespan, CORS, and controller registration."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.controllers import catalog, health, meals, normalize, reactions, review
from app.controllers.errors import register_error_handlers
from app.db import Base, SessionLocal, engine
from app.seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        seed(session)
    yield


app = FastAPI(title="AllerLog", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health.router)
app.include_router(normalize.router)
app.include_router(meals.router)
app.include_router(review.router)
app.include_router(catalog.router)
app.include_router(reactions.router)
register_error_handlers(app)
