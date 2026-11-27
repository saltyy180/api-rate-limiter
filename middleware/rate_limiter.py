import time
import redis
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

BLOCKED_UAS = ("sqlmap", "nikto", "nmap", "masscan", "zgrab")
BOT_UAS = (
    "python-requests", "aiohttp", "httpx", "curl", "wget",
    "scrapy", "puppeteer", "playwright", "headlesschrome", "bot", "spider"
)


class DistributedRateLimiter(BaseHTTPMiddleware):
    def __init__(self, app, redis_url, human_limit=10, human_window=30, bot_limit=2, bot_window=60):
        super().__init__(app)
        self.r = redis.from_url(redis_url, decode_responses=True)
        self.limits = {
            "human": (human_limit, human_window),
            "bot": (bot_limit, bot_window)
        }

    def check_tier(self, request):
        ua = request.headers.get("user-agent", "").lower().strip()
        lang = request.headers.get("accept-language", "")

        if not ua or any(x in ua for x in BLOCKED_UAS):
            return "blocked"
        if any(x in ua for x in BOT_UAS) or not lang:
            return "bot"
        return "human"

    async def dispatch(self, request, call_next):
        ip = request.client.host if request.client else "unknown"
        ua = request.headers.get("user-agent", "NONE")
        tier = self.check_tier(request)

        if tier == "blocked":
            print(f"[BLOCKED - 403] {ip} | ua={ua}")
            return JSONResponse(status_code=403, content={
                "status": "BLOCKED",
                "tier": "blocked",
                "message": "Request blocked due to suspicious or missing User-Agent."
            })

        limit, window = self.limits[tier]
        key = f"rl:{tier}:{ip}"
        now = time.time()

        # sliding window check
        pipe = self.r.pipeline()
        pipe.zremrangebyscore(key, 0, now - window)
        pipe.zcard(key)
        pipe.zadd(key, {str(now): now})
        pipe.expire(key, window)
        _, count, _, _ = pipe.execute()

        if count >= limit:
            if tier == "bot":
                print(f"[BOT STRICT - 429] {ip} | ua={ua}")
                return JSONResponse(status_code=429, content={
                    "status": "BOT_STRICT_RATE_LIMITED",
                    "tier": "bot_strict",
                    "message": f"Automated traffic detected. Limited to {limit} requests per {window}s.",
                    "retry_after": window
                })

            print(f"[RATE LIMITED - 429] {ip} | {count}/{limit} in {window}s")
            return JSONResponse(status_code=429, content={
                "status": "HUMAN_RATE_LIMITED",
                "tier": "human",
                "message": f"Too many requests. Try again in {window}s.",
                "retry_after": window
            })

        response = await call_next(request)
        response.headers["X-Client-Tier"] = "bot_strict" if tier == "bot" else "human"
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(limit - count - 1)
        return response
