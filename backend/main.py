from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Any, Optional
import httpx
from pattern_data import pattern_tiers
import asyncio

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

API_URL = "https://csfloat.com/api/v1/listings"
# DEFAULT_API_KEY = "GJSLeUp4gmX0P2do06TVjfo2IU24rVle"

MAX_RETRIES = 5
RETRY_BACKOFF = 1.5


async def fetch_listings_for_seed_resilient(
    client: httpx.AsyncClient,
    paint_seed: int,
    max_float: float,
    def_index: int,
    paint_index: int,
    api_key: str,
) -> List[Dict[str, Any]]:
    params = {
        "paint_seed": paint_seed,
        "max_float": max_float,
        "def_index": def_index,
        "paint_index": paint_index,
    }
    headers = {"Authorization": api_key}

    for attempt in range(MAX_RETRIES):
        try:
            response = await client.get(API_URL, params=params, headers=headers)
            if response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", 1))
                wait_time = retry_after if retry_after else (RETRY_BACKOFF ** attempt)
                print(f"Rate limited (429). Retrying in {wait_time:.1f}s...")
                await asyncio.sleep(wait_time)
                continue
            response.raise_for_status()
            data = response.json().get("data", [])
            print(f"Seed {paint_seed}: {len(data)} listings found")
            return data
        except httpx.HTTPStatusError as e:
            print(f"[HTTP ERROR] {e.response.status_code} for seed {paint_seed}")
            raise
        except Exception as e:
            print(f"[ERROR] Seed {paint_seed}: {e}")
            raise

    print(f"[FAILURE] Max retries exceeded for seed {paint_seed}")
    return []


@app.get("/generate-available-patterns")
async def generate_available_patterns(
    tier: str = Query(..., description="Pattern tier (e.g. tier1, tier2)"),
    def_index: int = Query(..., ge=0, description="Knife def_index"),
    paint_index: int = Query(..., ge=0, description="Finish paint_index"),
    max_float: float = Query(0.07, ge=0.0, le=1.0, description="Max float value"),
    api_key: Optional[str] = Query(None, description="Optional API key to override default"),
) -> Dict[str, List[Dict[str, Any]]]:
    tier_dict = pattern_tiers.get((def_index, paint_index))
    if not tier_dict:
        raise HTTPException(status_code=404, detail="No data for this knife/finish combo")

    seeds = tier_dict.get(tier.lower())
    if not seeds:
        raise HTTPException(status_code=404, detail=f"No seeds for tier '{tier}'")

    used_api_key = api_key

    results = []

    async with httpx.AsyncClient(timeout=15) as client:
        for seed in seeds:
            try:
                listings = await fetch_listings_for_seed_resilient(
                    client, seed, max_float, def_index, paint_index, used_api_key
                )
                if listings:
                    query_url = (
                        f"https://csfloat.com/search?"
                        f"paint_seed={seed}&max_float={max_float}"
                        f"&def_index={def_index}&paint_index={paint_index}"
                    )
                    results.append({
                        "seed": seed,
                        "queryUrl": query_url,
                        "listings": listings
                    })
            except Exception:
                continue

    return {"patterns": results}
