from fastapi import FastAPI


APP_NAME = "Product Quality Intelligence API"
APP_VERSION = "1.0.0"

app = FastAPI(title=APP_NAME, version=APP_VERSION)


@app.get("/api/v1/health")
async def health() -> dict[str, str]:
    return {
        "name": APP_NAME,
        "status": "healthy",
        "version": APP_VERSION,
    }
