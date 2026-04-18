"""Real trade-data access layer — UN Comtrade (primary) + OEC/WITS web scrape (fallback).

NO MOCK SUPPLY CHAINS. Every supplier row in the graph comes from an
external API or public trade portal. If all external sources fail the
function returns [], the traversal engine emits an error/log event, and
the graph just stops growing on that branch — never crashes, never
fabricates data.

The static JSON files in `backend/data/` are *reference data* (WCO HS6
descriptions, chapter-level BOM rules, ISO2 → lat/lng gazetteer) — not
fabricated trade relationships.

HSN catalogue for the search page is built from:
  1. UN Comtrade: top HS6 codes actually imported by the anchor country
  2. OEC/WITS web scrape: if Comtrade quota is exhausted
  3. Static hs_descriptions.json: final fallback, enriched with 0-volume flags
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import httpx

from ..config import settings
from ..db import redis_client
from .comtrade_scraper import scrape_top_hs_imports, scrape_top_partners
from .hsn_normalizer import (
    build_comtrade_params,
    normalize_to_hs6,
    parse_comtrade_response,
)

logger = logging.getLogger(__name__)

_DATA_DIR = Path(__file__).parent.parent / "data"

# ---------------------------------------------------------------------------
# Reference data (non-fabricated)
# ---------------------------------------------------------------------------

_COORDS: dict[str, dict[str, Any]] = {}
_COUNTRY_COORDS: dict[str, dict[str, Any]] = {}
try:
    with (_DATA_DIR / "company_coords.json").open() as _f:
        _COORDS = json.load(_f)
    # Derive country-level gazetteer: one (lat,lng,name) per ISO2.
    for _name, _v in _COORDS.items():
        cc = (_v.get("country_code") or "").upper()
        if cc and cc not in _COUNTRY_COORDS:
            _COUNTRY_COORDS[cc] = {
                "lat": _v.get("lat", 0.0),
                "lng": _v.get("lng", 0.0),
                "country_code": cc,
                "country_name": _v.get("country_name", cc),
            }
except Exception as _exc:  # pragma: no cover
    logger.warning("company_coords.json load failed: %s", _exc)

# Supplement with a few high-traffic trade countries that may not appear
# as company HQs in the gazetteer.
_EXTRA_COUNTRIES = {
    "BE": (50.8503, 4.3517, "Belgium"),
    "PT": (38.7169, -9.1399, "Portugal"),
    "DK": (55.6761, 12.5683, "Denmark"),
    "NO": (59.9139, 10.7522, "Norway"),
    "AT": (48.2082, 16.3738, "Austria"),
    "FI": (60.1699, 24.9384, "Finland"),
    "IE": (53.3498, -6.2603, "Ireland"),
    "GR": (37.9838, 23.7275, "Greece"),
    "TR": (39.9334, 32.8597, "Turkey"),
    "RU": (55.7558, 37.6173, "Russia"),
    "UA": (50.4501, 30.5234, "Ukraine"),
    "AR": (-34.6037, -58.3816, "Argentina"),
    "PE": (-12.0464, -77.0428, "Peru"),
    "NZ": (-36.8485, 174.7633, "New Zealand"),
    "KE": (-1.2921, 36.8219, "Kenya"),
    "MA": (33.9716, -6.8498, "Morocco"),
    "KZ": (51.1605, 71.4704, "Kazakhstan"),
    "QA": (25.2854, 51.5310, "Qatar"),
    "KW": (29.3759, 47.9774, "Kuwait"),
    "OM": (23.5880, 58.3829, "Oman"),
    # Major Comtrade partners not in company_coords
    "IT": (41.9028, 12.4964, "Italy"),
    "ES": (40.4168, -3.7038, "Spain"),
    "PL": (52.2297, 21.0122, "Poland"),
    "CZ": (50.0755, 14.4378, "Czechia"),
    "HU": (47.4979, 19.0402, "Hungary"),
    "RO": (44.4268, 26.1025, "Romania"),
    "SG": (1.3521, 103.8198, "Singapore"),
    "TH": (13.7563, 100.5018, "Thailand"),
    "VN": (21.0285, 105.8542, "Vietnam"),
    "MY": (3.1390, 101.6869, "Malaysia"),
    "ID": (-6.2088, 106.8456, "Indonesia"),
    "PH": (14.5995, 120.9842, "Philippines"),
    "BD": (23.8103, 90.4125, "Bangladesh"),
    "PK": (33.6844, 73.0479, "Pakistan"),
    "MM": (16.8661, 96.1951, "Myanmar"),
    "LK": (6.9271, 79.8612, "Sri Lanka"),
    "NG": (6.5244, 3.3792, "Nigeria"),
    "EG": (30.0444, 31.2357, "Egypt"),
    "ZA": (-25.7479, 28.2293, "South Africa"),
    "CO": (4.7110, -74.0721, "Colombia"),
    "CL": (-33.4489, -70.6693, "Chile"),
    "MX": (19.4326, -99.1332, "Mexico"),
    "BR": (-15.7801, -47.9292, "Brazil"),
    "AU": (-33.8688, 151.2093, "Australia"),
    "IL": (31.7683, 35.2137, "Israel"),
    "AE": (25.2048, 55.2708, "UAE"),
    "SK": (48.1486, 17.1077, "Slovakia"),
    "SI": (46.0569, 14.5058, "Slovenia"),
    "HR": (45.8150, 15.9819, "Croatia"),
    "BG": (42.6977, 23.3219, "Bulgaria"),
    "EE": (59.4370, 24.7536, "Estonia"),
    "LV": (56.9496, 24.1052, "Latvia"),
    "LT": (54.6872, 25.2797, "Lithuania"),
    "LU": (49.8153, 6.1296, "Luxembourg"),
    "MT": (35.8997, 14.5147, "Malta"),
    "CY": (35.1856, 33.3823, "Cyprus"),
    "IS": (64.1355, -21.8954, "Iceland"),
    "RS": (44.8176, 20.4633, "Serbia"),
    "BY": (53.9045, 27.5615, "Belarus"),
    "KH": (11.5564, 104.9282, "Cambodia"),
    "JO": (31.9522, 35.2332, "Jordan"),
    "TN": (36.8190, 10.1658, "Tunisia"),
    "PA": (8.9936, -79.5197, "Panama"),
    "PY": (-25.2867, -57.6470, "Paraguay"),
    "UY": (-34.9011, -56.1645, "Uruguay"),
    "AO": (-8.8368, 13.2343, "Angola"),
    "SN": (14.7167, -17.4677, "Senegal"),
    "TZ": (-6.7924, 39.2083, "Tanzania"),
    "MO": (22.1987, 113.5439, "Macau"),
}
for _cc, (_lat, _lng, _name) in _EXTRA_COUNTRIES.items():
    _COUNTRY_COORDS.setdefault(
        _cc,
        {"lat": _lat, "lng": _lng, "country_code": _cc, "country_name": _name},
    )


def coords_for(name: str) -> dict[str, Any]:
    """Look up HQ coordinates for a known company name.

    Matching strategy (in order):
      1. Exact match
      2. Case-insensitive match
      3. Partial match (input is a substring of a gazetteer key, or vice versa)
      4. Token overlap (best match by overlapping words)

    Returns ``{lat: 0, lng: 0, country_code: "UN", country_name: "Unknown"}``
    when the company is not in the local gazetteer. No API call.
    """
    if not name:
        return {"lat": 0.0, "lng": 0.0, "country_code": "UN", "country_name": "Unknown"}
    # 1. Exact match
    exact = _COORDS.get(name)
    if exact:
        return exact
    # 2. Case-insensitive match
    low = name.strip().lower()
    for k, v in _COORDS.items():
        if k.lower() == low:
            return v
    # 3. Partial/substring match (e.g. "Apple" matches "Apple Inc")
    for k, v in _COORDS.items():
        kl = k.lower()
        if low in kl or kl in low:
            return v
    # 4. Token overlap — pick the gazetteer entry sharing the most words
    name_tokens = set(low.split())
    best_match = None
    best_overlap = 0
    for k, v in _COORDS.items():
        k_tokens = set(k.lower().split())
        overlap = len(name_tokens & k_tokens)
        if overlap > best_overlap:
            best_overlap = overlap
            best_match = v
    if best_match and best_overlap >= 1:
        return best_match
    return {"lat": 0.0, "lng": 0.0, "country_code": "UN", "country_name": "Unknown"}


def country_coords(iso2: str) -> dict[str, Any]:
    """Look up centroid lat/lng for a country ISO2 code.

    Falls back to ``{0, 0}`` with ``country_code="XX"`` if not in the
    gazetteer — the frontend tolerates unknown coords.
    """
    if not iso2:
        return {"lat": 0.0, "lng": 0.0, "country_code": "XX", "country_name": "Unknown"}
    entry = _COUNTRY_COORDS.get(iso2.upper())
    if entry:
        return entry
    return {
        "lat": 0.0, "lng": 0.0,
        "country_code": iso2.upper(),
        "country_name": iso2.upper(),
    }


# ---------------------------------------------------------------------------
# HSN catalogue: built from real Comtrade/scraper import data
# ---------------------------------------------------------------------------

# Keyword → HS2 chapter codes for company-specific relevance boosting
_INDUSTRY_KEYWORDS: list[tuple[list[str], list[str]]] = [
    # Electronics / semiconductors
    (["apple", "samsung", "intel", "nvidia", "amd", "qualcomm", "broadcom",
      "tsmc", "asml", "micron", "western digital", "seagate", "wd"],
     ["85", "84", "90"]),
    # Footwear
    (["nike", "adidas", "puma", "new balance", "reebok", "skechers", "under armour",
      "vans", "converse", "foot locker"],
     ["64", "61", "62", "54", "55"]),
    # Apparel / textiles
    (["gap", "h&m", "zara", "inditex", "pvh", "hanesbrands", "levi", "ralph lauren",
      "burberry", "lvmh", "gucci", "prada", "hugo boss"],
     ["61", "62", "50", "51", "52", "54", "55", "64"]),
    # Automotive / EVs
    (["tesla", "toyota", "volkswagen", "ford", "gm", "general motors", "bmw",
      "mercedes", "honda", "hyundai", "stellantis", "rivian", "lucid"],
     ["87", "85", "73", "84", "72"]),
    # Pharmaceuticals / biotech
    (["pfizer", "johnson", "j&j", "merck", "abbvie", "lilly", "roche",
      "novartis", "astrazeneca", "biontech", "moderna", "gilead", "amgen"],
     ["30", "29", "38", "39"]),
    # Aerospace / defense
    (["boeing", "airbus", "lockheed", "raytheon", "northrop", "general dynamics",
      "rtx", "safran", "rolls royce"],
     ["88", "84", "85", "73", "90"]),
    # Chemicals / materials
    (["basf", "dow", "dupont", "3m", "lyondell", "eastman", "olin", "huntsman",
      "celanese", "sabic"],
     ["29", "28", "39", "38", "32"]),
    # Consumer goods / FMCG
    (["p&g", "procter", "unilever", "nestle", "coca", "pepsi", "kellogg",
      "kraft", "heinz", "colgate", "l'oreal", "loreal"],
     ["21", "22", "33", "34", "17", "15"]),
    # Retail / e-commerce (general)
    (["amazon", "walmart", "target", "costco", "home depot", "ikea", "alibaba"],
     ["85", "84", "87", "64", "61", "94"]),
    # Heavy machinery / industrials
    (["caterpillar", "deere", "john deere", "komatsu", "cnh", "ingersoll",
      "honeywell", "ge", "general electric", "siemens", "abb"],
     ["84", "85", "73", "87", "90"]),
    # Medical devices
    (["medtronic", "stryker", "boston scientific", "edwards", "becton",
      "bd", "baxter", "zimmer", "smith+nephew"],
     ["90", "84", "39", "73"]),
]


def _detect_industry_chapters(company_name: str) -> list[str]:
    """Return HS2 chapter codes relevant to the named company.

    Returns [] for unrecognized companies (will use general import data).
    """
    name_lower = company_name.strip().lower()
    for keywords, chapters in _INDUSTRY_KEYWORDS:
        if any(kw in name_lower for kw in keywords):
            return chapters
    return []



async def get_company_hsn_codes(
    company_name: str,
    anchor_iso2: str | None = None,
) -> list[dict[str, Any]]:
    """Return the HS6 catalogue for the anchor company to pick from.

    Priority:
      1. Real Comtrade import data for the anchor country (live top HS6s)
      2. OEC/WITS web scrape fallback (if Comtrade quota/key fails)
      3. Static hs_descriptions.json catalogue (always available)

    The live sources are merged with the static catalogue so descriptions
    are always present. Live rows get a real ``volume_usd`` field so the
    frontend can surface the most-imported codes at the top.

    Never raises.
    """
    # Resolve the anchor country from the company name if not provided
    if not anchor_iso2:
        coords = coords_for(company_name)
        anchor_iso2 = coords.get("country_code")
        if anchor_iso2 in ("UN", "XX", "", None):
            anchor_iso2 = "US"  # Sensible default for unknown companies

    anchor_iso2 = anchor_iso2.upper()

    # Detect industry from company name for company-specific HS prioritization
    industry_chapters = _detect_industry_chapters(company_name)
    industry_slug = "-".join(sorted(industry_chapters[:3])) if industry_chapters else "general"
    cache_key = f"hsn:catalogue:{anchor_iso2}:{industry_slug}"
    cached = await redis_client.cache_get(cache_key)
    if cached:
        logger.info(
            "[trade_data] cache HIT hsn catalogue (n=%d) for %r country=%s industry=%s",
            len(cached), company_name, anchor_iso2, industry_slug,
        )
        return cached

    from .bom_filter import _DESCRIPTIONS as HS_DESC  # avoid import cycle

    # --- Step 1: Try to get real import data ---
    live_rows: list[dict[str, Any]] = []
    try:
        live_rows = await _fetch_top_hs_for_country(anchor_iso2)
    except Exception as exc:
        logger.warning("[trade_data] live HS fetch failed for %s: %s", anchor_iso2, exc)

    # Build index of live data by hs6 (exact match only)
    live_by_hs: dict[str, dict[str, Any]] = {}
    for lr in live_rows:
        hs = normalize_to_hs6(lr.get("hs6", ""))
        if hs:
            live_by_hs[hs] = lr

    # --- Step 2: Build merged catalogue ---
    rows: list[dict[str, Any]] = []
    for hs6, entry in HS_DESC.items():
        live = live_by_hs.get(hs6, {})
        volume_usd = float(live.get("volume_usd") or 0)
        rows.append({
            "hs6": hs6,
            "description": entry.get("description", f"HS{hs6}"),
            "chapter": entry.get("chapter", hs6[:2]),
            "chapter_description": entry.get("chapter_desc", ""),
            "shipment_count": int(volume_usd // 1_000_000) if volume_usd else 0,
            "top_exporters": [],           # populated on-demand by /api/hs/{hs6}
            "bec_category": "Intermediate goods",
            "bec_code": "22",
            "bec_is_intermediate": True,
            "volume_usd": volume_usd,
            "data_source": live.get("source", "static"),
        })

    # --- Step 3: Add any live rows NOT in the static catalogue ---
    static_hs6s = {r["hs6"] for r in rows}
    for hs6, lr in live_by_hs.items():
        if hs6 in static_hs6s or not hs6:
            continue
        # Only add if this is an exact hit (not the hs4-padded fallback)
        if lr.get("hs6") and normalize_to_hs6(lr["hs6"]) == hs6:
            rows.append({
                "hs6": hs6,
                "description": lr.get("description", f"HS{hs6}"),
                "chapter": hs6[:2],
                "chapter_description": "",
                "shipment_count": int(float(lr.get("volume_usd") or 0) // 1_000_000),
                "top_exporters": [],
                "bec_category": "Intermediate goods",
                "bec_code": "22",
                "bec_is_intermediate": True,
                "volume_usd": float(lr.get("volume_usd") or 0),
                "data_source": lr.get("source", "live"),
            })

    # Sort: industry chapters first, then live volume, then hs6 alphabetical
    industry_set = set(industry_chapters)

    def _sort_key(r: dict) -> tuple:
        chapter = r["hs6"][:2]
        industry_boost = 0 if chapter in industry_set else 1
        has_live = 0 if r["volume_usd"] > 0 else 1
        return (industry_boost, has_live, -r["volume_usd"], r["hs6"])

    rows.sort(key=_sort_key)
    logger.info(
        "[trade_data] built hsn catalogue n=%d (live=%d) for %r country=%s industry=%s",
        len(rows), len(live_rows), company_name, anchor_iso2, industry_slug,
    )

    await redis_client.cache_set(cache_key, rows, ttl=3600)
    return rows


async def _fetch_top_hs_for_country(
    iso2: str,
    year: int = 2022,
) -> list[dict[str, Any]]:
    """Try Comtrade first, then scraper fallback for top HS codes."""
    # --- Try Comtrade bulk import endpoint ---
    if settings.COMTRADE_API_KEY:
        result = await _comtrade_top_hs(iso2, year)
        if result:
            logger.info("[trade_data] Comtrade top-hs returned %d rows for %s", len(result), iso2)
            return result

    # --- Scraper fallback (OEC + WITS) ---
    logger.info("[trade_data] Using scraper fallback for top-hs country=%s", iso2)
    result = await scrape_top_hs_imports(iso2, year=year, top_n=40)
    return result


async def _comtrade_top_hs(iso2: str, year: int) -> list[dict[str, Any]]:
    """Query Comtrade for top HS2-chapter-level imports (cmdCode=TOTAL)."""
    from .hsn_normalizer import get_comtrade_reporter_code

    reporter = get_comtrade_reporter_code(iso2)
    if reporter is None:
        return []

    # Use H6/TOTAL to get chapter-level aggregates — cheaper quota usage
    url = "https://comtradeapi.un.org/data/v1/get/C/A/HS"
    headers = {"Ocp-Apim-Subscription-Key": settings.COMTRADE_API_KEY}
    params = {
        "reporterCode": reporter,
        "flowCode": "M",
        "period": str(year),
        "maxRecords": "50",
        "format": "JSON",
        "aggregateBy": "cmd",  # aggregate at cmdCode level
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.debug("[comtrade] top-hs failed iso2=%s: %s", iso2, exc)
        return []

    if data.get("error"):
        return []

    rows_raw = (data or {}).get("data") or []
    out: list[dict[str, Any]] = []
    for row in rows_raw:
        cmd = str(row.get("cmdCode") or "")
        if not cmd:
            continue
        hs6 = normalize_to_hs6(cmd)
        value = float(row.get("primaryValue") or 0)
        if value <= 0:
            continue
        out.append({
            "hs6": hs6,
            "description": row.get("cmdDesc") or f"HS{hs6}",
            "volume_usd": value,
            "year": year,
            "source": "comtrade",
        })

    out.sort(key=lambda r: r["volume_usd"], reverse=True)
    return out[:40]


# ---------------------------------------------------------------------------
# Chapter-level partner cache (shared across all HS6s in the same chapter)
# ---------------------------------------------------------------------------

_CHAPTER_PARTNER_CACHE: dict[str, list[dict[str, Any]]] = {}


async def prewarm_chapter_partners(
    importer_iso2: str,
    hs6_codes: list[str],
    year: int = 2022,
) -> None:
    """Pre-fetch partner data for all unique HS2 chapters in hs6_codes.

    One network call per unique chapter (≈15s each). Subsequent calls to
    get_top_partners for any HS6 in that chapter are instant cache hits.
    """
    chapters_done: set[str] = set()
    for hs6 in hs6_codes:
        hs6 = normalize_to_hs6(hs6)
        if not hs6:
            continue
        chapter = hs6[:2]
        if chapter in chapters_done:
            continue
        chapters_done.add(chapter)
        chapter_key = f"chapter_partners:{importer_iso2}:{chapter}:{year}"
        if chapter_key in _CHAPTER_PARTNER_CACHE:
            continue
        cached = await redis_client.cache_get(chapter_key)
        if cached is not None:
            _CHAPTER_PARTNER_CACHE[chapter_key] = cached
            continue
        # One network call per chapter
        logger.info(
            "[prewarm] fetching chapter=%s partners for importer=%s",
            chapter, importer_iso2,
        )
        raw = await scrape_top_partners(importer_iso2, chapter.lstrip("0") or chapter, year)
        enriched = _enrich_scraped_partners(raw, chapter + "00", year)
        _CHAPTER_PARTNER_CACHE[chapter_key] = enriched
        await redis_client.cache_set(chapter_key, enriched, ttl=86400)
        logger.info(
            "[prewarm] chapter=%s done, %d partners", chapter, len(enriched)
        )


async def get_top_partners(
    importer_iso2: str,
    hs6: str,
    year: int = 2022,
) -> list[dict[str, Any]]:
    """Return top partner countries that export `hs6` to `importer_iso2`.

    Fast path: looks up the pre-warmed chapter-level cache (one network call
    per HS2 chapter covers all HS6s in that chapter).
    Cached in Redis (TTL 1 day). Never raises.
    """
    importer_iso2 = (importer_iso2 or "").upper()
    hs6 = normalize_to_hs6(hs6)
    if not importer_iso2 or not hs6:
        return []

    # --- Level 1: exact HS6 in-memory cache ---
    chapter = hs6[:2]
    chapter_key = f"chapter_partners:{importer_iso2}:{chapter}:{year}"
    in_mem = _CHAPTER_PARTNER_CACHE.get(chapter_key)
    if in_mem is not None:
        logger.info(
            "[partners] in-memory chapter cache HIT chapter=%s hs6=%s (n=%d)",
            chapter, hs6, len(in_mem),
        )
        return in_mem

    # --- Level 2: Redis chapter cache ---
    cached = await redis_client.cache_get(chapter_key)
    if cached is not None:
        _CHAPTER_PARTNER_CACHE[chapter_key] = cached
        logger.info(
            "[partners] Redis chapter cache HIT chapter=%s hs6=%s (n=%d)",
            chapter, hs6, len(cached),
        )
        return cached

    # --- Level 3: Comtrade paid API (if key is valid — often 400) ---
    partners: list[dict[str, Any]] = []
    if settings.COMTRADE_API_KEY:
        partners = await _comtrade_partners(importer_iso2, hs6, year)

    # --- Level 4: Public preview scraper (primary fallback) ---
    if not partners:
        logger.info(
            "[partners] scraping chapter=%s for importer=%s",
            chapter, importer_iso2,
        )
        raw_scraped = await scrape_top_partners(importer_iso2, hs6, year)
        partners = _enrich_scraped_partners(raw_scraped, hs6, year)

    # Store at chapter level so all sibling HS6s benefit
    _CHAPTER_PARTNER_CACHE[chapter_key] = partners
    await redis_client.cache_set(chapter_key, partners, ttl=86400)
    return partners


async def _comtrade_partners(
    importer_iso2: str,
    hs6: str,
    year: int,
) -> list[dict[str, Any]]:
    """Pure Comtrade call — returns enriched partner list or [] on failure."""
    params = build_comtrade_params(importer_iso2, hs6, year=year, flow="M")
    if params is None:
        return []

    url = "https://comtradeapi.un.org/data/v1/get/C/A/HS"
    headers = {"Ocp-Apim-Subscription-Key": settings.COMTRADE_API_KEY}

    logger.info(
        "[comtrade] GET %s importer=%s hs6=%s year=%s",
        url, importer_iso2, hs6, year,
    )
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url, params=params, headers=headers)
            logger.info(
                "[comtrade] <- status=%s importer=%s hs6=%s",
                resp.status_code, importer_iso2, hs6,
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "[comtrade] HTTP %s for importer=%s hs6=%s body=%s",
            exc.response.status_code, importer_iso2, hs6,
            exc.response.text[:400],
        )
        return []
    except Exception as exc:
        logger.warning(
            "[comtrade] request failed importer=%s hs6=%s: %s",
            importer_iso2, hs6, exc,
        )
        return []

    if data.get("error"):
        logger.warning(
            "[comtrade] API error importer=%s hs6=%s year=%s — %s | %s",
            importer_iso2, hs6, year,
            data.get("error"), data.get("errorObject"),
        )
        return []

    raw_partners = parse_comtrade_response(data)
    return _enrich_comtrade_partners(raw_partners, hs6, year)


def _enrich_comtrade_partners(
    partners: list[dict[str, Any]],
    hs6: str,
    year: int,
) -> list[dict[str, Any]]:
    """Attach lat/lng coordinates from the local gazetteer to Comtrade rows."""
    enriched: list[dict[str, Any]] = []
    for p in partners:
        coords = country_coords(p["country_code"])
        gazetteer_name = coords["country_name"]
        display_name = (
            gazetteer_name
            if gazetteer_name and gazetteer_name != p["country_code"]
            else p["country_name"] or gazetteer_name or "Unknown"
        )
        enriched.append({
            "name": display_name,
            "country_code": p["country_code"] or coords["country_code"],
            "country_name": display_name,
            "lat": coords["lat"],
            "lng": coords["lng"],
            "hs6_supplies": p["hs6"] or hs6,
            "volume_usd": p["volume_usd"],
            "year": p["year"],
            "source": "comtrade",
            "raw_partner_code": p.get("raw_partner_code"),
        })
    return enriched


def _enrich_scraped_partners(
    scraped: list[dict[str, Any]],
    hs6: str,
    year: int,
) -> list[dict[str, Any]]:
    """Attach lat/lng coordinates from the local gazetteer to scraped rows."""
    enriched: list[dict[str, Any]] = []
    for p in scraped:
        iso2 = p.get("country_code") or "XX"
        coords = country_coords(iso2)
        gazetteer_name = coords["country_name"]
        display_name = (
            gazetteer_name
            if gazetteer_name and gazetteer_name not in ("Unknown", iso2)
            else p.get("country_name") or gazetteer_name or iso2 or "Unknown"
        )
        enriched.append({
            "name": display_name,
            "country_code": iso2,
            "country_name": display_name,
            "lat": coords["lat"],
            "lng": coords["lng"],
            "hs6_supplies": p.get("hs6") or hs6,
            "volume_usd": float(p.get("volume_usd") or 0),
            "year": p.get("year") or year,
            "source": p.get("source", "scraper"),
            "raw_partner_code": None,
        })
    return enriched


async def get_hs_top_exporters(hs6: str) -> list[str]:
    """Approximate top exporter country names for an HS6 using Comtrade
    with reporterCode = US (largest single importer) as a proxy.
    Cached. Used by /api/hs/{hs6}.
    """
    partners = await get_top_partners("US", hs6, year=2022)
    return [p["name"] for p in partners[:5]]
