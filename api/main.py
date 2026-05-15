from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routers.checks import router as checks_router
from api.routers.training import router as training_router

app = FastAPI(title="CoverCheck API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(checks_router)
app.include_router(training_router)

@app.get("/health")
async def health():
    return {"status": "ok"}
