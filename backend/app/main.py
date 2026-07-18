from fastapi import FastAPI

app = FastAPI(title="Portfolio Monitor API")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
