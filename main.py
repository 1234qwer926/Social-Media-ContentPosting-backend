from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from contextlib import asynccontextmanager

from database import engine, Base
from routers import posts

# Create tables
Base.metadata.create_all(bind=engine)

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from scheduler_job import run_scraping_job
import asyncio

scheduler = AsyncIOScheduler()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Run once at startup
    asyncio.create_task(run_scraping_job())
    
    # Schedule every 30 minutes
    scheduler.add_job(run_scraping_job, 'interval', minutes=30)
    scheduler.start()
    yield
    # Shutdown: Stop the apscheduler
    scheduler.shutdown()

app = FastAPI(title="Social Media Poster Backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(posts.router, prefix="/api")

@app.get("/")
def read_root():
    return {"message": "Social Media Posting System Backend API"}

if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
