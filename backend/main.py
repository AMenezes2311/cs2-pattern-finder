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

MAX_RETRIES = 5
RETRY_BACKOFF = 1.5


async def fetch_all_listings_for_skin(
    client: httpx.AsyncClient,
    def_index: int,
    paint_index: int,
    max_float: float,
    api_key: str,
) -> List[Dict[str, Any]]:
    """
    Fetch all listings for a skin by making requests without paint_seed
    and systematically adjusting min_price to get all results.
    """
    headers = {"Authorization": api_key}
    all_listings = []
    min_price = 0  # Start from 0 cents
    
    while True:
        params = {
            "def_index": def_index,
            "paint_index": paint_index,
            "max_float": max_float,
            "min_price": min_price,
            "category": 1,
            "sort_by": "lowest_price",
        }
        
        for attempt in range(MAX_RETRIES):
            try:
                response = await client.get(API_URL, params=params, headers=headers)
                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", 1))
                    wait_time = retry_after if retry_after else (RETRY_BACKOFF ** attempt)
                    print(f"Rate limited (429). Retrying in {wait_time:.1f}s...")
                    await asyncio.sleep(wait_time)
                    continue
                print(def_index, paint_index)
                response.raise_for_status()
                data = response.json().get("data", [])
                print(f"Min price {min_price}: {len(data)} listings found")
                
                if not data:
                    # No more results, we're done
                    return all_listings
                
                all_listings.extend(data)
                
                # If we got less than 50 results, we've reached the end
                if len(data) < 50:
                    return all_listings
                
                # Find the highest price in this batch to set as the new min_price
                max_price_in_batch = max(item.get("price", 0) for item in data)
                min_price = max_price_in_batch + 1  # Add 1 cent to avoid duplicates
                
                break  # Success, break out of retry loop
                
            except httpx.HTTPStatusError as e:
                print(f"[HTTP ERROR] {e.response.status_code} for min_price {min_price}")
                if attempt == MAX_RETRIES - 1:
                    raise
            except Exception as e:
                print(f"[ERROR] Min price {min_price}: {e}")
                if attempt == MAX_RETRIES - 1:
                    raise
    
    return all_listings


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
    # Butterfly P2 has different paint_index
    if def_index == 515 and paint_index == 419:
        paint_index = 618

    tier_dict = pattern_tiers.get((def_index, paint_index))
    print(def_index, paint_index)
    if not tier_dict:
        raise HTTPException(status_code=404, detail="No data for this knife/finish combo")

    seeds = tier_dict.get(tier.lower())
    if not seeds:
        raise HTTPException(status_code=404, detail=f"No seeds for tier '{tier}'")

    used_api_key = api_key

    # Fetch all listings for this skin
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            all_listings = await fetch_all_listings_for_skin(
                client, def_index, paint_index, max_float, used_api_key
            )
            print(f"Total listings fetched: {len(all_listings)}")
            
            # Debug: Show what paint seeds we're looking for
            print(f"Looking for paint seeds: {seeds}")
            
            # Debug: Show what paint seeds we actually got from the API
            if all_listings:
                paint_seeds_found = set(listing['item']['paint_seed'] for listing in all_listings)
                print(f"Paint seeds found in API response: {sorted(paint_seeds_found)}")
                
                # Debug: Show structure of first listing
                if len(all_listings) > 0:
                    first_listing = all_listings[0]
                    print(f"First listing keys: {list(first_listing.keys())}")
                    print(f"First listing paint_seed: {first_listing['item']['paint_seed']}")
                
                # Debug: Print all listings with their paint seeds
                print("\n=== ALL LISTING ===")
                for i, listing in enumerate(all_listings):
                    paint_seed = listing['item']['paint_seed']
                    price = listing.get("price", "N/A")
                    print(f"Listing {i+1}: paint_seed={paint_seed}, price={price/100}")
                print("=== END ALL LISTINGS ===\n")
            else:
                print("No listings fetched from API")
            
            # Filter listings by paint seed and organize results
            results = []
            for seed in seeds:
                seed_listings = [listing for listing in all_listings if listing['item']['paint_seed'] == seed]
                print(f"Seed {seed}: found {len(seed_listings)} listings")
                if seed_listings:
                    query_url = (
                        f"https://csfloat.com/search?category=1&sort_by=lowest_price&"
                        f"paint_seed={seed}&max_float={max_float}"
                        f"&def_index={def_index}&paint_index={paint_index}"
                    )
                    results.append({
                        "seed": seed,
                        "queryUrl": query_url,
                        "listings": seed_listings
                    })
            return {"patterns": results}
            
        except Exception as e:
            print(f"Error fetching listings: {e}")
            raise HTTPException(status_code=500, detail=f"Error fetching listings: {str(e)}")