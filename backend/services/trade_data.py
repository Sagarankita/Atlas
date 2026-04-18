"""Real trade-data access layer — UN Comtrade + ImportYeti (best-effort).

NO MOCK SUPPLY CHAINS. Every supplier row in the graph comes from an
external API. If all external sources fail the function returns [], the
traversal engine emits an error/log event, and the graph just stops
growing on that branch — never crashes, never fabricates data.

The static JSON files in `backend/data/` are *reference data* (WCO HS6
descriptions, chapter-level BOM rules, ISO2 → lat/lng gazetteer) — not
fabricated trade relationships.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import httpx

from ..config import settings
from ..db import redis_client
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
# HSN browse list (reference-data only; NO fabricated shipment counts)
# ---------------------------------------------------------------------------


async def get_company_hsn_codes(company_name: str) -> list[dict[str, Any]]:
    """Return the HS6 catalogue for the anchor company to pick from.

    This is the WCO/UN HS6 description list (reference data) so the user
    can pick any HS6 to trace. Per-code live stats (`shipment_count`,
    `top_exporters`) are populated lazily by `/api/hs/{hs6}` via
    Comtrade — we do NOT eagerly fire 200 Comtrade calls here.

    Never raises.
    """
    cache_key = f"hsn:catalogue"
    cached = await redis_client.cache_get(cache_key)
    if cached:
        logger.info("[trade_data] cache HIT hsn catalogue (n=%d) for %r",
                    len(cached), company_name)
        return cached

    from .bom_filter import _DESCRIPTIONS as HS_DESC  # avoid import cycle

    rows: list[dict[str, Any]] = []
    for hs6, entry in HS_DESC.items():
        rows.append({
            "hs6": hs6,
            "description": entry.get("description", f"HS{hs6}"),
            "chapter": entry.get("chapter", hs6[:2]),
            "chapter_description": entry.get("chapter_desc", ""),
            "shipment_count": 0,          # populated on-demand by /api/hs/{hs6}
            "top_exporters": [],          # populated on-demand by /api/hs/{hs6}
            "bec_category": "Intermediate goods",
            "bec_code": "22",
            "bec_is_intermediate": True,
        })
    # Sort by chapter for nicer browse UX.
    rows.sort(key=lambda r: r["hs6"])
    logger.info("[trade_data] built hsn catalogue n=%d for %r", len(rows), company_name)

    await redis_client.cache_set(cache_key, rows, ttl=3600)
    return rows


# ---------------------------------------------------------------------------
# Supplier resolution via UN Comtrade
# ---------------------------------------------------------------------------


async def get_top_partners(
    importer_iso2: str,
    hs6: str,
    year: int = 2022,
) -> list[dict[str, Any]]:
    """Return top partner countries that export `hs6` to `importer_iso2`.

    Pure Comtrade call. Cached in Redis (TTL 1 day) keyed on
    ``(importer, hs6, year)``. Never raises.
    """
    importer_iso2 = (importer_iso2 or "").upper()
    hs6 = normalize_to_hs6(hs6)
    if not importer_iso2 or not hs6:
        return []

    cache_key = f"comtrade:{importer_iso2}:{hs6}:{year}"
    cached = await redis_client.cache_get(cache_key)
    if cached is not None:
        logger.info(
            "[comtrade] cache HIT importer=%s hs6=%s year=%s (n=%d)",
            importer_iso2, hs6, year, len(cached),
        )
        return cached

    params = build_comtrade_params(importer_iso2, hs6, year=year, flow="M")
    if params is None:
        logger.warning(
            "[comtrade] country %s not in reporter map — skipping hs6=%s",
            importer_iso2, hs6,
        )
        await redis_client.cache_set(cache_key, [], ttl=3600)
        return []
    if not settings.COMTRADE_API_KEY:
        logger.warning(
            "[comtrade] COMTRADE_API_KEY not set — returning [] for %s hs6=%s",
            importer_iso2, hs6,
        )
        await redis_client.cache_set(cache_key, [], ttl=300)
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
        await redis_client.cache_set(cache_key, [], ttl=300)
        return []
    except Exception as exc:
        logger.warning(
            "[comtrade] request failed importer=%s hs6=%s: %s",
            importer_iso2, hs6, exc,
        )
        await redis_client.cache_set(cache_key, [], ttl=300)
        return []

    if data.get("error"):
        logger.warning(
            "[comtrade] API error importer=%s hs6=%s year=%s — %s | %s",
            importer_iso2, hs6, year,
            data.get("error"), data.get("errorObject"),
        )
        await redis_client.cache_set(cache_key, [], ttl=300)
        return []

    partners = parse_comtrade_response(data)
    logger.info(
        "[comtrade] parsed %d partners for importer=%s hs6=%s",
        len(partners), importer_iso2, hs6,
    )

    # Enrich with centroid coordinates from the local gazetteer.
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

    if not enriched and year > 2019:
        fallback_year = year - 1
        logger.info(
            "[comtrade] 0 partners for year=%s, retrying year=%s importer=%s hs6=%s",
            year, fallback_year, importer_iso2, hs6,
        )
        return await get_top_partners(importer_iso2, hs6, year=fallback_year)

    await redis_client.cache_set(cache_key, enriched, ttl=86400)
    return enriched


async def get_hs_top_exporters(hs6: str) -> list[str]:
    """Approximate top exporter country names for an HS6 using Comtrade
    with reporterCode = World-aggregate flow. Cached. Used by /api/hs/{hs6}.

    UN Comtrade does not expose a cheap "world top exporters per HS6"
    single call without subscription tiers — as a pragmatic proxy we use
    the US as a reporter (largest single importer) and return the partners
    of its imports for that HS6. Non-ideal but honest and real-data.
    """
    partners = await get_top_partners("US", hs6, year=2022)
    return [p["name"] for p in partners[:5]]
