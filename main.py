from fastapi import FastAPI
from middleware.rate_limiter import DistributedRateLimiter

app = FastAPI()

app.add_middleware(
    DistributedRateLimiter,
    redis_url="redis://localhost:6379",
    human_limit=10,
    human_window=30,
    bot_limit=2,
    bot_window=60
)

@app.get("/")
def root():
    return {"status": "ok", "message": "Request allowed"}
