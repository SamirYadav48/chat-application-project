from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# Import your routers
from auth_routes import router as auth_router
from websocket_routes import router as websocket_router
from room_routes import router as room_router
from database import engine
from models import Base

# Create database tables
Base.metadata.create_all(bind=engine)

# Create FastAPI app
app = FastAPI(
    title="Chat Application",
    description="Real-time chat application with JWT authentication",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this properly for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(websocket_router)
app.include_router(room_router)

@app.get("/")
async def root():
    return {
        "message": "Chat Application API",
        "docs": "/docs",
        "websocket": "/ws/{room_id}?token=your_jwt_token"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )