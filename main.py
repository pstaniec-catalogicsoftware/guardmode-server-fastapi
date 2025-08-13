from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import users as users_router
from app.routers import agents as agents_router
from app.routers import auth as auth_router
from app.routers import api_keys as api_keys_router
from app.routers import users_self as users_self_router
from app.database import engine, Base, seed_admin_user

app = FastAPI(
    title="My FastAPI App",
    description="A simple FastAPI application",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "Hello World"}

@app.get("/items/{item_id}")
async def read_item(item_id: int, q: str = None):
    return {"item_id": item_id, "q": q}

@app.post("/items/")
async def create_item(item: dict):
    return {"item": item, "message": "Item created"}

# Routers
app.include_router(users_router.router)
app.include_router(agents_router.router)
app.include_router(auth_router.router)
app.include_router(api_keys_router.router)
app.include_router(users_self_router.router)

# Ensure metadata is created for any unmigrated environments (optional safety)
try:
    Base.metadata.create_all(bind=engine)
except Exception:
    # In strict environments rely on Alembic only
    pass


@app.on_event("startup")
def _seed_admin():
    seed_admin_user()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)