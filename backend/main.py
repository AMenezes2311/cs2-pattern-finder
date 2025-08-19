from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Any, Optional
import httpx
from pattern_data_improved import (
    PATTERN_DATA, KnifeType, FinishType, TierType,
    get_pattern_combination, get_all_knives, get_finishes_for_knife,
    get_tiers_for_combination, get_seeds_for_tier
)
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

# Helper functions to get knife and finish names from enums
def get_knife_name(knife_type: KnifeType) -> str:
    """Get the display name for a knife type"""
    return knife_type.value[1]

def get_finish_name(finish_type: FinishType) -> str:
    """Get the display name for a finish type"""
    return finish_type.value[1]

# Special cases where the API uses different paint_index than the pattern data
# Format: (def_index, pattern_paint_index): api_paint_index
API_PAINT_INDEX_MAPPING = {
    (515, 419): 618,  # Butterfly Knife Phase 2
    # Add more special cases here as needed
}

def get_api_paint_index(def_index: int, pattern_paint_index: int) -> int:
    """
    Get the correct paint_index to use for API calls.
    Returns the API paint_index if there's a special case, otherwise returns the pattern paint_index.
    """
    return API_PAINT_INDEX_MAPPING.get((def_index, pattern_paint_index), pattern_paint_index)

def get_available_options():
    """
    Analyze PATTERN_DATA to determine available options for filtering
    """
    # Get all available knife/finish combinations
    available_combinations = {}
    knife_finish_map = {}
    
    for combo in PATTERN_DATA:
        knife_name = get_knife_name(combo.knife)
        finish_name = get_finish_name(combo.finish)
        
        if knife_name not in available_combinations:
            available_combinations[knife_name] = []
        available_combinations[knife_name].append(finish_name)
        
        # Store the mapping for reverse lookup
        key = f"{knife_name}_{finish_name}"
        api_paint_index = get_api_paint_index(combo.def_index, combo.paint_index)
        knife_finish_map[key] = {
            "def_index": combo.def_index,
            "pattern_paint_index": combo.paint_index,
            "api_paint_index": api_paint_index,
            "available_tiers": list(combo.tiers.keys())
        }
    
    return {
        "knives": list(available_combinations.keys()),
        "finishes_by_knife": available_combinations,
        "tiers_by_combination": knife_finish_map
    }

@app.get("/available-options")
async def get_available_options_endpoint():
    """
    Get available options for filtering dropdowns
    """
    return get_available_options()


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
    # The paint_index parameter can be either the pattern paint_index or the API paint_index
    # We need to determine which one it is and find the correct pattern combination
    
    # First, try to find the combination using the paint_index as pattern paint_index
    combo = None
    for pattern_combo in PATTERN_DATA:
        if pattern_combo.def_index == def_index and pattern_combo.paint_index == paint_index:
            combo = pattern_combo
            break
    
    # If not found, it might be the API paint_index, so we need to reverse the mapping
    if not combo:
        # Check if this is a special case where API paint_index != pattern paint_index
        for (pattern_def, pattern_paint), api_paint in API_PAINT_INDEX_MAPPING.items():
            if pattern_def == def_index and api_paint == paint_index:
                # Found the reverse mapping, now look for the pattern combination
                for pattern_combo in PATTERN_DATA:
                    if pattern_combo.def_index == pattern_def and pattern_combo.paint_index == pattern_paint:
                        combo = pattern_combo
                        break
                break
    
    if not combo:
        raise HTTPException(status_code=404, detail="No data for this knife/finish combo")
    
    # Get the correct API paint_index for API calls
    api_paint_index = get_api_paint_index(combo.def_index, combo.paint_index)

    seeds = combo.tiers.get(tier.lower())
    if not seeds:
        raise HTTPException(status_code=404, detail=f"No seeds for tier '{tier}'")

    used_api_key = api_key

    # Fetch all listings for this skin
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            all_listings = await fetch_all_listings_for_skin(
                client, def_index, api_paint_index, max_float, used_api_key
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
                        f"&def_index={def_index}&paint_index={api_paint_index}"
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