"""Web scraper fallback for trade partner data.

When the UN Comtrade API fails (quota, bad key, network), this module
provides best-effort data using:

  1. UN Comtrade Public Preview API — free, no key required
     https://comtradeapi.un.org/public/v1/preview/C/A/HS
     Limit: 500 records/request, ~500 requests/day per IP
  2. OEC (Observatory of Economic Complexity) — MIT/Datawheel
     https://oec.world/api/olap-proxy/data (JSON, no key required)

SCRAPING POLICY:
  - Only public, unauthenticated endpoints
  - Rate-limits: asyncio.sleep between calls
  - All errors are swallowed and return [] so callers never crash
"""
from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Shared browser-like headers to avoid bot rejection
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, */*",
    "Accept-Language": "en-US,en;q=0.9",
}

# Comtrade public preview API — no subscription key needed
_COMTRADE_PREVIEW_URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"

# ISO2 → Comtrade reporter numeric code (duplicated from hsn_normalizer for independence)
_ISO2_TO_REPORTER: dict[str, int] = {
    "US": 842, "CN": 156, "IN": 356, "TW": 490, "JP": 392, "DE": 276,
    "KR": 410, "VN": 704, "GB": 826, "FR": 251, "NL": 528, "SG": 702,
    "MY": 458, "TH": 764, "ID": 360, "MX": 484, "BR": 76,  "AU": 36,
    "CA": 124, "CH": 756, "SE": 752, "IT": 380, "ES": 724, "PL": 616,
    "CZ": 203, "HU": 348, "RO": 642, "SA": 682, "AE": 784, "IL": 376,
    "ZA": 710, "NG": 566, "EG": 818, "PK": 586, "BD": 50,  "LK": 144,
    "MM": 104, "PH": 608, "CL": 152, "CO": 170,
    "AT": 40,  "BE": 56,  "BG": 100, "BY": 112, "KH": 116, "HR": 191,
    "CY": 196, "DK": 208, "EE": 233, "FI": 246, "GR": 300, "HK": 344,
    "IS": 352, "IE": 372, "JO": 400, "KE": 404, "KG": 417, "LV": 428,
    "LT": 440, "LU": 442, "MO": 446, "MT": 470, "MA": 504, "NZ": 554,
    "NO": 579, "PA": 591, "PE": 604, "PT": 620, "RU": 643, "RS": 688,
    "SK": 703, "SI": 705, "TN": 788, "TR": 792, "UA": 804, "UY": 858,
    "CR": 188, "DO": 214, "PY": 600, "AR": 32,  "OM": 512, "QA": 634,
    "KW": 414, "KZ": 398, "AO": 24,  "SN": 686, "TZ": 834,
}

# Comtrade numeric code → ISO2 (reverse map)
_REPORTER_TO_ISO2: dict[int, str] = {v: k for k, v in _ISO2_TO_REPORTER.items()}

# ISO2 → readable country name (for when API returns null partnerDesc)
_ISO2_TO_NAME: dict[str, str] = {
    "US": "United States", "CN": "China", "IN": "India", "TW": "Taiwan",
    "JP": "Japan", "DE": "Germany", "KR": "South Korea", "VN": "Vietnam",
    "GB": "United Kingdom", "FR": "France", "NL": "Netherlands", "SG": "Singapore",
    "MY": "Malaysia", "TH": "Thailand", "ID": "Indonesia", "MX": "Mexico",
    "BR": "Brazil", "AU": "Australia", "CA": "Canada", "CH": "Switzerland",
    "SE": "Sweden", "IT": "Italy", "ES": "Spain", "PL": "Poland",
    "CZ": "Czechia", "HU": "Hungary", "RO": "Romania", "SA": "Saudi Arabia",
    "AE": "UAE", "IL": "Israel", "ZA": "South Africa", "NG": "Nigeria",
    "EG": "Egypt", "PK": "Pakistan", "BD": "Bangladesh", "LK": "Sri Lanka",
    "MM": "Myanmar", "PH": "Philippines", "CL": "Chile", "CO": "Colombia",
    "AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "BY": "Belarus",
    "KH": "Cambodia", "HR": "Croatia", "DK": "Denmark", "EE": "Estonia",
    "FI": "Finland", "GR": "Greece", "HK": "Hong Kong", "IS": "Iceland",
    "IE": "Ireland", "JO": "Jordan", "KE": "Kenya", "LV": "Latvia",
    "LT": "Lithuania", "LU": "Luxembourg", "MO": "Macau", "MT": "Malta",
    "MA": "Morocco", "NZ": "New Zealand", "NO": "Norway", "PA": "Panama",
    "PE": "Peru", "PT": "Portugal", "RU": "Russia", "RS": "Serbia",
    "SK": "Slovakia", "SI": "Slovenia", "TN": "Tunisia", "TR": "Turkey",
    "UA": "Ukraine", "UY": "Uruguay", "CR": "Costa Rica", "DO": "Dominican Rep.",
    "PY": "Paraguay", "AR": "Argentina", "OM": "Oman", "QA": "Qatar",
    "KW": "Kuwait", "KZ": "Kazakhstan", "AO": "Angola", "SN": "Senegal",
    "TZ": "Tanzania",
}

# ISO2 → OEC ISO3 reverse (for scraper)
_ISO2_TO_ISO3_INV = {v: v for v in _ISO2_TO_NAME}  # placeholder; actual iso3 in _ISO2_TO_ISO3 below


# Aggregate partner codes to skip (world totals, areas n.e.s.)
_SKIP_PARTNERS = {0, 472, 899, 918}


async def scrape_top_partners(
    importer_iso2: str,
    hs6: str,
    year: int = 2022,
    timeout: float = 12.0,
) -> list[dict[str, Any]]:
    """Return top exporting countries for ``hs6`` to ``importer_iso2``.

    Uses the UN Comtrade public preview API (no key needed).
    Falls back to OEC on failure.

    Returns a list of dicts with keys:
      country_code (ISO2), country_name, volume_usd, hs6, year, source

    Never raises. Returns [] on all failures.
    """
    importer_iso2 = (importer_iso2 or "").upper()
    hs6 = re.sub(r"\D", "", str(hs6))[:6].zfill(6) if hs6 else ""
    if not importer_iso2 or not hs6:
        return []

    # Source 1: Comtrade public preview (best, no key needed)
    result = await _comtrade_preview_partners(importer_iso2, hs6, year, timeout)
    if result:
        logger.info(
            "[scraper] Comtrade preview returned %d partners for importer=%s hs6=%s",
            len(result), importer_iso2, hs6,
        )
        return result

    await asyncio.sleep(0.4)

    # Source 2: OEC JSON API
    result = await _oec_partners(importer_iso2, hs6, year, timeout)
    if result:
        logger.info(
            "[scraper] OEC returned %d partners for importer=%s hs6=%s",
            len(result), importer_iso2, hs6,
        )
    return result


# ---------------------------------------------------------------------------
# Source 1: Comtrade Public Preview (no API key)
# ---------------------------------------------------------------------------

async def _comtrade_preview_partners(
    importer_iso2: str,
    hs6: str,
    year: int,
    timeout: float,
) -> list[dict[str, Any]]:
    """Query Comtrade public preview for top exporters to importer for hs6.

    The preview API doesn't support 6-digit HS codes directly — it works
    best with HS2 chapter codes. We use the HS2 chapter (first 2 digits)
    as the cmdCode to get partner-level data for that chapter.
    """
    reporter = _ISO2_TO_REPORTER.get(importer_iso2)
    if reporter is None:
        return []

    # Use HS2 chapter code — preview API supports this level for partner breakdown
    hs2_chapter = hs6[:2].lstrip("0") or hs6[:2]

    params = {
        "reporterCode": reporter,
        "flowCode": "M",
        "period": str(year),
        "cmdCode": hs2_chapter,
        "maxRecords": 500,
    }
    try:
        async with httpx.AsyncClient(
            timeout=timeout, headers=_HEADERS, follow_redirects=True,
        ) as client:
            resp = await client.get(_COMTRADE_PREVIEW_URL, params=params)
            if resp.status_code != 200:
                logger.debug(
                    "[comtrade-preview] HTTP %s importer=%s hs6=%s",
                    resp.status_code, importer_iso2, hs6,
                )
                return []
            data = resp.json()
    except Exception as exc:
        logger.debug(
            "[comtrade-preview] request failed importer=%s hs6=%s: %s",
            importer_iso2, hs6, exc,
        )
        return []

    return _parse_preview_response(data, hs6, year)


def _parse_preview_response(
    data: dict, hs6: str, year: int
) -> list[dict[str, Any]]:
    """Parse Comtrade preview response into partner rows."""
    rows = (data or {}).get("data") or []
    out: list[dict[str, Any]] = []
    for row in rows:
        partner_code = row.get("partnerCode")
        try:
            partner_int = int(partner_code) if partner_code is not None else None
        except (TypeError, ValueError):
            partner_int = None

        if partner_int in _SKIP_PARTNERS:
            continue

        value = float(row.get("primaryValue") or row.get("cifvalue") or 0)
        if value <= 0:
            continue

        iso2 = _REPORTER_TO_ISO2.get(partner_int, "XX") if partner_int else "XX"
        # Prefer partnerDesc from API; fall back to name lookup or ISO2
        partner_desc = row.get("partnerDesc") or row.get("partnerISO") or ""
        if partner_desc and len(partner_desc) > 2:
            country_name = partner_desc
        else:
            country_name = _ISO2_TO_NAME.get(iso2, iso2 or "Unknown")


        out.append({
            "country_code": iso2,
            "country_name": country_name,
            "volume_usd": value,
            "hs6": hs6,
            "year": year,
            "source": "comtrade_preview",
            "raw_partner_code": partner_int,
        })

    out.sort(key=lambda r: r["volume_usd"], reverse=True)
    return out[:10]



# ---------------------------------------------------------------------------
# Source 2: OEC JSON API
# ---------------------------------------------------------------------------

# ISO2 → OEC country ISO3 (lowercase)
_ISO2_TO_ISO3: dict[str, str] = {
    "US": "usa", "CN": "chn", "IN": "ind", "TW": "twn", "JP": "jpn",
    "DE": "deu", "KR": "kor", "VN": "vnm", "GB": "gbr", "FR": "fra",
    "NL": "nld", "SG": "sgp", "MY": "mys", "TH": "tha", "ID": "idn",
    "MX": "mex", "BR": "bra", "AU": "aus", "CA": "can", "CH": "che",
    "SE": "swe", "IT": "ita", "ES": "esp", "PL": "pol", "CZ": "cze",
    "HU": "hun", "RO": "rou", "SA": "sau", "AE": "are", "IL": "isr",
    "ZA": "zaf", "NG": "nga", "EG": "egy", "PK": "pak", "BD": "bgd",
    "LK": "lka", "MM": "mmr", "PH": "phl", "CL": "chl", "CO": "col",
    "AT": "aut", "BE": "bel", "BG": "bgr", "BY": "blr", "KH": "khm",
    "HR": "hrv", "DK": "dnk", "EE": "est", "FI": "fin", "GR": "grc",
    "HK": "hkg", "IE": "irl", "JO": "jor", "KE": "ken", "LV": "lva",
    "LT": "ltu", "MA": "mar", "NZ": "nzl", "NO": "nor", "PE": "per",
    "PT": "prt", "RU": "rus", "RS": "srb", "SK": "svk", "SI": "svn",
    "TN": "tun", "TR": "tur", "UA": "ukr", "UY": "ury", "AR": "arg",
    "QA": "qat", "KW": "kwt", "OM": "omn", "KZ": "kaz", "MO": "mac",
}
_ISO3_TO_ISO2: dict[str, str] = {v: k for k, v in _ISO2_TO_ISO3.items()}


async def _oec_partners(
    importer_iso2: str,
    hs6: str,
    year: int,
    timeout: float,
) -> list[dict[str, Any]]:
    """Query OEC's public OLAP proxy for top exporters to importer for hs6."""
    importer_iso3 = _ISO2_TO_ISO3.get(importer_iso2)
    if not importer_iso3:
        return []

    url = "https://oec.world/api/olap-proxy/data"
    params = {
        "cube": "trade_i_baci_a_22",
        "drilldowns": "Exporter Country",
        "measures": "Trade Value",
        "Year": str(year),
        "Importer Country": importer_iso3,
        # OEC uses HS6 string directly without padding
        "HS6": str(int(hs6)) if hs6.isdigit() else hs6,
        "sparse": "true",
        "limit": "20",
    }
    try:
        async with httpx.AsyncClient(
            timeout=timeout, headers=_HEADERS, follow_redirects=True,
        ) as client:
            resp = await client.get(url, params=params)
            if resp.status_code != 200:
                return []
            data = resp.json()
    except Exception as exc:
        logger.debug("[oec] request failed importer=%s hs6=%s: %s", importer_iso2, hs6, exc)
        return []

    rows = data.get("data", []) or []
    out: list[dict[str, Any]] = []
    for row in rows:
        exporter_iso3 = (row.get("Exporter Country ID") or "").lower()
        exporter_name = row.get("Exporter Country") or exporter_iso3
        value = float(row.get("Trade Value") or 0)
        if value <= 0:
            continue
        iso2 = _ISO3_TO_ISO2.get(exporter_iso3, "XX")
        out.append({
            "country_code": iso2,
            "country_name": exporter_name,
            "volume_usd": value,
            "hs6": hs6,
            "year": year,
            "source": "oec",
            "raw_partner_code": None,
        })

    out.sort(key=lambda r: r["volume_usd"], reverse=True)
    return out[:10]


# ---------------------------------------------------------------------------
# Top HS imports for a country (for HSN picker)
# ---------------------------------------------------------------------------

async def scrape_top_hs_imports(
    importer_iso2: str,
    year: int = 2022,
    top_n: int = 30,
    timeout: float = 15.0,
) -> list[dict[str, Any]]:
    """Return the top HS6 codes (by import value) for importer_iso2.

    Uses Comtrade public preview API (no key needed).
    Returns list of dicts: {hs6, description, volume_usd, year, source}
    Never raises.
    """
    importer_iso2 = (importer_iso2 or "").upper()
    if not importer_iso2:
        return []

    reporter = _ISO2_TO_REPORTER.get(importer_iso2)
    if reporter is None:
        return []

    # Query top imports — no cmdCode filter to get all products
    params = {
        "reporterCode": reporter,
        "flowCode": "M",
        "period": str(year),
        "maxRecords": 500,
    }
    try:
        async with httpx.AsyncClient(
            timeout=timeout, headers=_HEADERS, follow_redirects=True,
        ) as client:
            resp = await client.get(_COMTRADE_PREVIEW_URL, params=params)
            if resp.status_code != 200:
                logger.debug(
                    "[comtrade-preview] top-hs HTTP %s importer=%s",
                    resp.status_code, importer_iso2,
                )
                return []
            data = resp.json()
    except Exception as exc:
        logger.debug(
            "[comtrade-preview] top-hs failed importer=%s: %s", importer_iso2, exc,
        )
        return []

    rows = (data or {}).get("data") or []

    # Aggregate by HS6 (sum across partners)
    hs_agg: dict[str, float] = {}
    hs_desc: dict[str, str] = {}
    for row in rows:
        cmd = str(row.get("cmdCode") or "")
        if not cmd:
            continue
        # Only include 6-digit codes (leaf level)
        digits = re.sub(r"\D", "", cmd)
        if len(digits) != 6:
            continue

        hs6 = digits
        value = float(row.get("primaryValue") or row.get("cifvalue") or 0)
        if value <= 0:
            continue

        hs_agg[hs6] = hs_agg.get(hs6, 0.0) + value
        if hs6 not in hs_desc:
            hs_desc[hs6] = row.get("cmdDesc") or f"HS{hs6}"

    out = [
        {
            "hs6": hs6,
            "description": hs_desc.get(hs6, f"HS{hs6}"),
            "volume_usd": vol,
            "year": year,
            "source": "comtrade_preview",
        }
        for hs6, vol in hs_agg.items()
        if vol > 0
    ]
    out.sort(key=lambda r: r["volume_usd"], reverse=True)
    logger.info(
        "[comtrade-preview] top-hs returned %d rows for importer=%s",
        len(out), importer_iso2,
    )
    return out[:top_n]
