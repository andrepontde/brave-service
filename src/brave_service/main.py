import os

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from brave_service.api.v1.routes import v1_router

app = FastAPI()
app.add_middleware(
	CORSMiddleware,
	allow_origins=[
		origin.strip()
		for origin in os.getenv(
			"CORS_ORIGINS",
			"http://localhost:5173,http://127.0.0.1:5173",
		).split(",")
		if origin.strip()
	],
	allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
	allow_headers=["Authorization", "Content-Type"],
)
app.include_router(v1_router, prefix="/api/v1")

def main() -> None:
	uvicorn.run(
		"brave_service.main:app",
		host=os.getenv("HOST", "127.0.0.1"),
		port=int(os.getenv("PORT", "8000")),
	)