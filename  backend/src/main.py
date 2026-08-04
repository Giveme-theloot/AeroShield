
from fastapi import FastAPI, HTTPException
import httpx
import os

app = FastAPI(title="AeroShield Backend")

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/lookup")
async def lookup(gtin: str):
    url = f"https://world.openfoodfacts.org/api/v0/product/{gtin}.json"
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, timeout=10)
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Lookup failed")
    data = resp.json()
    return {
        "found": data.get("status") == 1,
        "product": data.get("product", {})
    }

@app.post("/parse")
async def parse_ingredients(ingredients_text: str):
    return {
        "ingredients_text": ingredients_text,
        "ingredients": [i.strip() for i in ingredients_text.split(",") if i.strip()],
        "triggers": [],
        "explanation": "Placeholder — integrate Claude server-side here."
    }