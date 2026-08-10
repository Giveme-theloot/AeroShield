from pydoc import text
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx
import os
from dotenv import load_dotenv
import json, re 
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))

CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY")
CLAUDE_URL = os.getenv("CLAUDE_URL", "https://api.anthropic.com/v1/complete")

app = FastAPI(title="AeroShield Backend")

class ParseRequest(BaseModel):
    ingredients_text: str
    max_tokens: int = 800

@app.get("/health")
async def health():
    return {"status": "ok"}

async def call_claude(prompt: str, max_tokens: int = 800):
    # Local dev mock when no CLAUDE_API_KEY provided
    if not CLAUDE_API_KEY:
        return {
            "mock": True,
            "text": (
                '{"ingredients":["water","glycerin","fragrance"],'
                '"triggers":[{"name":"fragrance","reason":"strong scent","confidence":0.7}],'
                '"score":45,"explanation":"Fragrance may trigger sensitive users."}'
            )
        }
    # Real call (keeps existing implementation)
    headers = {
        "Authorization": f"Bearer {CLAUDE_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "claude-2.1",
        "prompt": prompt,
        "max_tokens_to_sample": max_tokens,
        "temperature": 0.0,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(CLAUDE_URL, json=payload, headers=headers)
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Claude API error: {resp.status_code}")
    return resp.json()

@app.post("/parse")
async def parse_ingredients(req: ParseRequest):
    prompt = (
        "You are an assistant that extracts ingredients and flags potential asthma triggers.\n"
        "Input ingredient list:\n"
        f"{req.ingredients_text}\n\n"
        "Return ONLY a JSON object with keys:\n"
        "- ingredients: list of ingredient strings (cleaned)\n"
        "- triggers: list of objects with keys: name, reason, confidence (0-1)\n"
        "- score: integer 0-100 (higher = greater risk)\n"
        "- explanation: short text explanation\n"
        "Output must be valid JSON only (no extra commentary)."
    )
    try:
        resp = await call_claude(prompt, max_tokens=req.max_tokens)
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

# Extract text from Claude response (response shape varies)
    text = None
    if isinstance(resp, dict):
        text = resp.get("completion") or resp.get("text") or resp.get("output") or resp.get("response")
        if not text:
            for v in resp.values():
                if isinstance(v, str):
                    text = v
                    break

    if not text:
        raise HTTPException(status_code=502, detail="No text returned from Claude")

# Try to pull JSON object from returned text
    m = re.search(r"(\{[\s\S]*\})", text)
    candidate = m.group(1) if m else text.strip()
    try:
        parsed = json.loads(candidate)
    except Exception:
        raise HTTPException(status_code=502, detail="Could not parse JSON from Claude response")

    parsed.setdefault("ingredients", [])
    parsed.setdefault("triggers", [])
    parsed.setdefault("score", 0)
    parsed.setdefault("explanation", "")

    return {"source": "claude", "result": parsed}
#pkill -f "uvicorn" || true