from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import PROJECT_NAME, API_V1_STR
from app.database import init_db, SessionLocal
from app.api.routes_payments import router as payments_router
from app.api.routes_analytics import router as analytics_router
from app.api.routes_simulation import router as simulation_router
from app.engine.simulator import seed_database
from app.models import Payment

BASE_DIR = Path(__file__).resolve().parent

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler: initializes tables and seed data if database is empty."""
    init_db()
    db = SessionLocal()
    try:
        # Check if database has any payments, if not seed default cases
        count = db.query(Payment).count()
        if count == 0:
            print("🚀 Initializing RevPilot with default sample payment scenarios...")
            seed_database(db)
            print("✅ Default sample cases seeded successfully!")
    finally:
        db.close()
    yield

app = FastAPI(
    title=PROJECT_NAME,
    description="Intelligent AI Revenue Recovery Agent for Failed Payment Workflows",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(payments_router, prefix=API_V1_STR)
app.include_router(analytics_router, prefix=API_V1_STR)
app.include_router(simulation_router, prefix=API_V1_STR)

# Mount Static Files
static_dir = BASE_DIR / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
def serve_dashboard():
    """Serves the main RevPilot dashboard UI."""
    index_file = static_dir / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": f"Welcome to {PROJECT_NAME}. UI is initializing..."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
