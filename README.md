# api-rate-limiter

built a sliding window rate limiter middleware for FastAPI using Redis. wanted to experiment with catching basic scrapers and bot traffic before they actually hit the endpoints instead of just treating every IP the same.

## what it does

checks incoming headers (`User-Agent` and `Accept-Language`) and splits traffic into 3 buckets:
- **human** - normal browser headers, gets 10 reqs every 30s
- **bot (strict)** - stuff like `curl`, `python-requests`, headless browsers, or missing language headers. locked down to 2 reqs per minute
- **blocked** - empty user-agents or scanner signatures (`sqlmap`, `nikto`, etc). instant 403

uses redis pipelines so the sliding window checks stay fast and atomic.

## running it locally

you'll need docker (or just a local redis server running on port 6379) and python.

1. start redis:
```bash
docker-compose up -d
```

2. install packages:
```bash
pip install -r requirements.txt
```

3. start the api:
```bash
python -m uvicorn main:app --reload
```

## quick test

if you wanna test the tiers with curl:

```bash
# normal browser check
curl -i -H "User-Agent: Mozilla/5.0" -H "Accept-Language: en-US" http://127.0.0.1:8000

# bot tier (triggers after 2 hits)
curl -i http://127.0.0.1:8000

# instant 403 block
curl -i -H "User-Agent: sqlmap/1.7" http://127.0.0.1:8000
```
