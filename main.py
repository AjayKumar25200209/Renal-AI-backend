
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from Routers.auth import router as auth_router
from Routers.users import router as users_router

app = FastAPI(
    title="RENAL AI",
    description="Autonomous Healthcare Appointment Coordination Agent",
    version="1.0.0"
)


# --------------------------------------------------
# CORS MIDDLEWARE
# --------------------------------------------------

allowed_origins = [
    "http://localhost:5173",  # Vite
    "http://localhost:3000",  # React
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


# --------------------------------------------------
# ROUTERS
# --------------------------------------------------

app.include_router(auth_router)
app.include_router(users_router)


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/")
async def root():
    return {
        "message": "Welcome to RENAL AI",
        "status": "active"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "RENAL AI"
    }


# --------------------------------------------------
# RUN SERVER
# --------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
