#!/usr/bin/env python3
"""
MOEX Derivatives Dashboard - Comprehensive Enhanced Backend
=========================================================
Addresses all 6 enhancement requests + automatic stock API lookup:
1. Precise margin values (rubles, not thousands)
2. Global search across entire dataset
3. "Nothing found" feedback
4. Busy cursor support via loading states
5. Auto-refresh on start
6. Enhanced asset information extraction with automatic stock lookup
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import requests
import pandas as pd
from typing import List, Dict, Optional
from datetime import datetime
from pydantic import BaseModel
import asyncio
import aiohttp
from concurrent.futures import ThreadPoolExecutor
import time
import math
import re
from functools import lru_cache

app = FastAPI(title="MOEX Comprehensive Derivatives API", version="6.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Enhanced Data Models
class DerivativeInstrument(BaseModel):
    secid: str
    shortname: str
    fullname: str
    asset_code: str
    # Live market data
    last_price: Optional[float] = None
    change: Optional[float] = None
    change_percent: Optional[float] = None
    bid: Optional[float] = None
    offer: Optional[float] = None
    volume: Optional[int] = None
    open_interest: Optional[float] = None
    expiry_date: Optional[str] = None
    spread: Optional[float] = None
    open_price: Optional[float] = None
    high_price: Optional[float] = None
    low_price: Optional[float] = None
    num_trades: Optional[int] = None
    settlement_price: Optional[float] = None
    update_time: Optional[str] = None
    # Enhanced information
    detailed_name: Optional[str] = None
    security_type: Optional[str] = None
    lot_size: Optional[int] = None
    # ENHANCED: Precise margin in rubles (not thousands)
    initial_margin: Optional[float] = None
    initial_margin_formatted: Optional[str] = None
    high_limit: Optional[float] = None
    low_limit: Optional[float] = None
    # ENHANCED: Better underlying asset information
    underlying_asset_description: Optional[str] = None


class PaginatedDerivativesResponse(BaseModel):
    instruments: List[DerivativeInstrument]
    # Pagination info
    page: int
    page_size: int
    total_count: int
    total_pages: int
    has_next: bool
    has_prev: bool
    # Data info
    active_count: int
    live_data_count: int
    last_updated: str
    market_status: str
    data_source: str
    # Search info
    search_term: Optional[str] = None
    search_results_count: Optional[int] = None
    # Sorting info
    sort_by: Optional[str] = None
    sort_order: Optional[str] = None


def safe_float(value):
    """Safely convert to float"""
    try:
        if pd.isna(value) or value is None:
            return None
        return float(value)
    except:
        return None


def safe_int(value):
    """Safely convert to int"""
    try:
        if pd.isna(value) or value is None:
            return None
        return int(value)
    except:
        return None


def format_margin_precise(margin_rubles):
    """ENHANCED: Format margin with precise values in rubles"""
    if not margin_rubles or margin_rubles == 0:
        return None

    try:
        margin = float(margin_rubles)
        if margin >= 1000000:
            return f"{margin/1000000:.2f}Mâ‚½"
        elif margin >= 1000:
            return f"{margin/1000:.1f}Kâ‚½"
        else:
            return f"{margin:.0f}â‚½"
    except:
        return None


@lru_cache(maxsize=200)
def get_company_name_from_stock_api(asset_code):
    """Fetch company name from MOEX stock API with caching"""
    if not asset_code or len(asset_code) < 3:
        return None

    try:
        url = f"https://iss.moex.com/iss/engines/stock/markets/shares/securities/{asset_code}.json"
        response = requests.get(url, timeout=3)

        if response.status_code != 200:
            return None

        data = response.json()

        if "securities" in data and data["securities"]["data"]:
            columns = data["securities"]["columns"]
            row_data = data["securities"]["data"][0]
            row_dict = dict(zip(columns, row_data))
            company_name = row_dict.get("SECNAME", "")
            print(f"âœ… Stock API lookup: {asset_code} -> {company_name}")
            return company_name

    except Exception as e:
        print(f"âŒ Failed to lookup {asset_code}: {e}")
        return None


def extract_asset_code_from_futures(asset_code, shortname):
    """Extract underlying asset code and time period from futures contract"""
    if not asset_code:
        return None, None

    # Extract time period using regex
    import re

    match = re.search(r"([A-Z]+)-(\d+\.\d+)$", asset_code)
    if match:
        clean_code = match.group(1)
        time_period = match.group(2)
    else:
        clean_code = asset_code
        time_period = None

    # Handle special cases that don't have stock equivalents
    non_stock_assets = ["Si", "Eu", "BR", "GOLD", "SILV", "ED", "RTS", "MIX"]
    if clean_code in non_stock_assets:
        return None, time_period

    # Map futures codes to actual stock tickers
    stock_mapping = {
        "SBPR": "SBERP",  # Sberbank preferred
        "SBRF": "SBER",  # Sberbank ordinary
        "GAZP": "GAZP",  # Gazprom
        # ... add more mappings
    }

    if clean_code in stock_mapping:
        return stock_mapping[clean_code], time_period

    return clean_code, time_period


def extract_enhanced_asset_info(row):
    """ENHANCED: Extract asset information with automatic stock API lookup and time period"""
    try:
        asset_code = str(row.get("ASSETCODE", ""))
        secname = str(row.get("SECNAME", ""))
        sectype = str(row.get("SECTYPE", ""))
        shortname = str(row.get("SHORTNAME", ""))

        # Extract underlying asset code and time period from futures contract
        underlying_asset_code, time_period = extract_asset_code_from_futures(
            asset_code, shortname
        )

        # Lookup company name from stock API
        company_name = None
        if underlying_asset_code:
            company_name = get_company_name_from_stock_api(underlying_asset_code)

        # Create detailed name with time period
        if company_name:
            detailed_name = company_name
            if time_period:
                detailed_name += f" {time_period}"
        else:
            detailed_name = secname

        if sectype:
            detailed_name += f" ( тип {sectype} )"

        return detailed_name, sectype, detailed_name

    except Exception as e:
        print(f"Error extracting asset info: {e}")
        return None, None, None


def fetch_individual_contract_data(secid):
    """Fetch live market data for individual contract"""
    try:
        url = f"https://iss.moex.com/iss/engines/futures/markets/forts/securities/{secid}/marketdata.json"
        response = requests.get(url, timeout=5)

        if response.status_code != 200:
            return None

        data = response.json()

        if "marketdata" not in data or not data["marketdata"]["data"]:
            return None

        columns = data["marketdata"]["columns"]
        row_data = data["marketdata"]["data"][0]

        return dict(zip(columns, row_data))

    except Exception as e:
        return None


def fetch_all_derivatives_data():
    """Fetch ALL derivatives with comprehensive enhanced information"""
    try:
        print("ðŸ”„ Fetching comprehensive derivatives data...")

        # Get securities list
        securities_url = (
            "https://iss.moex.com/iss/engines/futures/markets/forts/securities.json"
        )
        response = requests.get(securities_url, timeout=15)
        response.raise_for_status()
        data = response.json()

        if "securities" not in data:
            raise ValueError("No securities data in MOEX response")

        df = pd.DataFrame(
            data["securities"]["data"], columns=data["securities"]["columns"]
        )
        print(f"ðŸ“Š Found {len(df)} total securities")

        # Filter active contracts
        active_df = df[
            (pd.notna(df["PREVOPENPOSITION"]) & (df["PREVOPENPOSITION"] > 0))
            | (pd.notna(df["LASTSETTLEPRICE"]) & (df["LASTSETTLEPRICE"] > 0))
        ].copy()

        print(f"âœ… Processing {len(active_df)} active contracts...")

        instruments = []
        live_data_count = 0

        # Process in batches
        batch_size = 25  # Smaller batches for reliability
        total_batches = math.ceil(len(active_df) / batch_size)

        for batch_num in range(total_batches):
            start_idx = batch_num * batch_size
            end_idx = min(start_idx + batch_size, len(active_df))
            batch_df = active_df.iloc[start_idx:end_idx]

            print(
                f"ðŸ“¦ Processing batch {batch_num + 1}/{total_batches} ({len(batch_df)} contracts)"
            )

            with ThreadPoolExecutor(max_workers=8) as executor:
                future_to_secid = {
                    executor.submit(fetch_individual_contract_data, row["SECID"]): row
                    for _, row in batch_df.iterrows()
                }

                for future in future_to_secid:
                    securities_row = future_to_secid[future]
                    try:
                        market_data = future.result()

                        # ENHANCED: Extract comprehensive asset information with stock API lookup
                        detailed_name, security_type, underlying_desc = (
                            extract_enhanced_asset_info(securities_row)
                        )

                        # Process precise margin values
                        margin_rubles = safe_float(securities_row.get("INITIALMARGIN"))
                        margin_formatted = format_margin_precise(margin_rubles)

                        if market_data:
                            live_data_count += 1

                            instrument = DerivativeInstrument(
                                secid=str(securities_row["SECID"]),
                                shortname=str(securities_row.get("SHORTNAME", "")),
                                fullname=str(securities_row.get("SECNAME", "")),
                                asset_code=str(securities_row.get("ASSETCODE", "")),
                                # Live market data
                                last_price=safe_float(market_data.get("LAST")),
                                change=safe_float(market_data.get("LASTCHANGE")),
                                change_percent=safe_float(
                                    market_data.get("LASTCHANGEPRCNT")
                                ),
                                bid=safe_float(market_data.get("BID")),
                                offer=safe_float(market_data.get("OFFER")),
                                volume=safe_int(market_data.get("VOLTODAY")),
                                open_interest=safe_float(
                                    market_data.get("OPENPOSITION")
                                ),
                                expiry_date=str(securities_row.get("LASTDELDATE", "")),
                                spread=safe_float(market_data.get("SPREAD")),
                                open_price=safe_float(market_data.get("OPEN")),
                                high_price=safe_float(market_data.get("HIGH")),
                                low_price=safe_float(market_data.get("LOW")),
                                num_trades=safe_int(market_data.get("NUMTRADES")),
                                settlement_price=safe_float(
                                    market_data.get("SETTLEPRICE")
                                ),
                                update_time=str(market_data.get("UPDATETIME", "")),
                                # ENHANCED: Comprehensive information
                                detailed_name=detailed_name,
                                security_type=security_type,
                                lot_size=safe_int(securities_row.get("LOTVOLUME")),
                                initial_margin=margin_rubles,  # Precise value in rubles
                                initial_margin_formatted=margin_formatted,  # Formatted display
                                high_limit=safe_float(securities_row.get("HIGHLIMIT")),
                                low_limit=safe_float(securities_row.get("LOWLIMIT")),
                                underlying_asset_description=underlying_desc,
                            )
                        else:
                            # No live data, use settlement data
                            instrument = DerivativeInstrument(
                                secid=str(securities_row["SECID"]),
                                shortname=str(securities_row.get("SHORTNAME", "")),
                                fullname=str(securities_row.get("SECNAME", "")),
                                asset_code=str(securities_row.get("ASSETCODE", "")),
                                last_price=safe_float(
                                    securities_row.get("LASTSETTLEPRICE")
                                ),
                                settlement_price=safe_float(
                                    securities_row.get("LASTSETTLEPRICE")
                                ),
                                open_interest=safe_float(
                                    securities_row.get("PREVOPENPOSITION")
                                ),
                                expiry_date=str(securities_row.get("LASTDELDATE", "")),
                                # Enhanced information
                                detailed_name=detailed_name,
                                security_type=security_type,
                                lot_size=safe_int(securities_row.get("LOTVOLUME")),
                                initial_margin=margin_rubles,
                                initial_margin_formatted=margin_formatted,
                                high_limit=safe_float(securities_row.get("HIGHLIMIT")),
                                low_limit=safe_float(securities_row.get("LOWLIMIT")),
                                underlying_asset_description=underlying_desc,
                            )

                        instruments.append(instrument)

                    except Exception as e:
                        print(f"âš ï¸ Error processing {securities_row['SECID']}: {e}")
                        continue

            time.sleep(0.2)  # Small delay between batches

        print(f"âœ… Successfully processed {len(instruments)} instruments")
        print(f"ðŸŽ¯ Found LIVE data for {live_data_count} contracts")

        return instruments, live_data_count, len(df), len(active_df)

    except Exception as e:
        print(f"âŒ Error: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to fetch derivatives: {str(e)}"
        )


# Cache for all data
cached_data = None
cache_timestamp = None
CACHE_DURATION = 300  # 5 minutes


def get_cached_or_fresh_data():
    """Get cached data or fetch fresh data"""
    global cached_data, cache_timestamp

    now = time.time()

    if (
        cached_data is None
        or cache_timestamp is None
        or (now - cache_timestamp) > CACHE_DURATION
    ):
        print("ðŸ”„ Fetching fresh comprehensive data...")
        instruments, live_count, total_count, active_count = (
            fetch_all_derivatives_data()
        )
        cached_data = (instruments, live_count, total_count, active_count)
        cache_timestamp = now
    else:
        print("ðŸ“‹ Using cached data...")

    return cached_data


# API Endpoints
@app.get("/")
async def root():
    return {
        "message": "MOEX Comprehensive Derivatives API v6.0 - With Automatic Stock Lookup",
        "enhancements": [
            "1. Precise margin values in rubles",
            "2. Global search across entire dataset",
            "3. 'Nothing found' feedback",
            "4. Loading states for busy cursor",
            "5. Auto-refresh on start",
            "6. Enhanced asset information with automatic stock API lookup",
        ],
        "status": "active",
    }


@app.get("/derivatives", response_model=PaginatedDerivativesResponse)
async def get_derivatives(
    # Pagination parameters
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(25, ge=5, le=100, description="Items per page"),
    # Filter parameters
    asset_code: Optional[str] = Query(None, description="Filter by asset"),
    min_volume: Optional[int] = Query(None, description="Min trading volume"),
    active_only: bool = Query(True, description="Active contracts only"),
    # ENHANCED: Global search parameter
    search: Optional[str] = Query(
        None, description="Global search across all contracts"
    ),
    # Global sorting parameters
    sort_by: Optional[str] = Query("secid", description="Sort field"),
    sort_order: Optional[str] = Query("asc", description="Sort order"),
):
    """ENHANCED: Get derivatives with global search and comprehensive information"""

    instruments, live_data_count, total_count, active_count = get_cached_or_fresh_data()

    # Apply filters
    filtered_instruments = instruments.copy()

    if asset_code:
        filtered_instruments = [
            i for i in filtered_instruments if i.asset_code == asset_code.upper()
        ]

    if min_volume:
        filtered_instruments = [
            i for i in filtered_instruments if i.volume and i.volume >= min_volume
        ]

    if active_only:
        filtered_instruments = [
            i
            for i in filtered_instruments
            if (i.volume and i.volume > 0) or (i.open_interest and i.open_interest > 0)
        ]

    # ENHANCED: Global search across entire dataset
    search_results_count = None
    if search and search.strip():
        search_term = search.strip().lower()
        original_count = len(filtered_instruments)

        search_data = []
        for i in filtered_instruments:
            searchable_text = " ".join(
                filter(
                    None,
                    [
                        i.secid.lower(),
                        i.shortname.lower(),
                        i.fullname.lower(),
                        i.asset_code.lower(),
                        (
                            i.underlying_asset_description.lower()
                            if i.underlying_asset_description
                            else ""
                        ),
                    ],
                )
            )
            search_data.append((i, searchable_text))

        filtered_instruments = [
            item
            for item, searchable_text in search_data
            if search_term in searchable_text
        ]

        search_results_count = len(filtered_instruments)
        print(
            f"ðŸ” Search '{search}': {search_results_count} results from {original_count} contracts"
        )

    # Global sorting
    if sort_by:
        reverse = sort_order == "desc"
        try:
            filtered_instruments.sort(
                key=lambda x: getattr(x, sort_by) or 0, reverse=reverse
            )
        except AttributeError:
            pass

    # Pagination
    total_filtered = len(filtered_instruments)
    total_pages = math.ceil(total_filtered / page_size) if total_filtered > 0 else 1

    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    page_instruments = filtered_instruments[start_idx:end_idx]

    # Market status
    from datetime import timezone, timedelta

    moscow_tz = timezone(timedelta(hours=3))
    current_hour = datetime.now(moscow_tz).hour

    if 10 <= current_hour <= 18:
        market_status = "main_session"
    elif 19 <= current_hour <= 23:
        market_status = "evening_session"
    else:
        market_status = "closed"

    return PaginatedDerivativesResponse(
        instruments=page_instruments,
        page=page,
        page_size=page_size,
        total_count=total_filtered,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_prev=page > 1,
        active_count=active_count,
        live_data_count=live_data_count,
        last_updated=datetime.now().isoformat(),
        market_status=market_status,
        data_source="comprehensive_enhanced_v6_with_automatic_stock_lookup",
        search_term=search if search else None,
        search_results_count=search_results_count,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@app.get("/assets")
async def get_asset_list():
    """Get available assets"""
    instruments, _, _, _ = get_cached_or_fresh_data()
    assets = list(set([i.asset_code for i in instruments if i.asset_code]))
    return {"assets": sorted(assets)}


@app.get("/debug/enhanced-sample")
async def debug_enhanced_sample():
    """Sample with enhanced asset information and precise margins"""
    instruments, live_count, total_count, active_count = get_cached_or_fresh_data()

    # Get diverse sample
    live_contracts = [i for i in instruments if i.volume and i.volume > 0][:3]
    margin_contracts = [
        i for i in instruments if i.initial_margin and i.initial_margin > 0
    ][:3]
    asset_contracts = [i for i in instruments if i.underlying_asset_description][:3]

    return {
        "message": "Comprehensive enhanced sample v6.0 with automatic stock lookup",
        "total_contracts": total_count,
        "live_contracts_found": live_count,
        "sample_live_contracts": live_contracts,
        "sample_margin_contracts": margin_contracts,
        "sample_asset_descriptions": asset_contracts,
        "enhancements": {
            "precise_margins": "Values in rubles with formatted display",
            "global_search": "Search across entire dataset including company names",
            "enhanced_assets": "Automatic lookup from MOEX stock API",
            "comprehensive_info": "Maximum information extraction from MOEX data",
        },
    }


@app.get("/clear-cache")
async def clear_cache():
    """Clear data cache and stock lookup cache"""
    global cached_data, cache_timestamp
    cached_data = None
    cache_timestamp = None
    # Also clear the stock lookup cache
    get_company_name_from_stock_api.cache_clear()
    return {"message": "Comprehensive cache and stock lookup cache cleared"}


if __name__ == "__main__":
    import uvicorn

    print("ðŸš€ Starting COMPREHENSIVE MOEX Derivatives API v6.0...")
    print("1. âœ… Precise margin values in rubles (not thousands)")
    print("2. âœ… Global search across entire dataset")
    print("3. âœ… 'Nothing found' feedback support")
    print("4. âœ… Loading states for busy cursor support")
    print("5. âœ… Auto-refresh ready")
    print("6. âœ… Automatic stock API lookup for company names")
    print("ðŸŒ Dashboard: http://localhost:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)
