
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from Routers.auth import router as auth_router


app = FastAPI(
    title="RENAL AI API",
    description="Login API for RENAL AI users.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
