"""HSN normalization + UN Comtrade query pipeline."""
from __future__ import annotations

import logging
import re
from typing import Any

# ---------------------------------------------------------------------------
# HSN Normalisation Pipeline
#
# INCOMING codes (from any data source):
#   1. Call normalize_to_hs6(raw_code) -> strips non-digits, truncates to 6
#   2. Call build_edge_metadata(raw_code, source_country, data_source) to get
#      the standard property dict for every Neo4j edge
#
# QUERYING Comtrade:
#   1. Call build_comtrade_params(importer_iso2, hs6) -> ready params dict.
#      Returns None if the country is not supported -> caller returns [].
#   2. Pass params directly to httpx GET request.
#   3. Call parse_comtrade_response(response.json()) -> clean supplier list.
#
# REVISION MISMATCH:
#   1. Call check_revision_mismatch(source_revision, target_revision)
#   2. Attach the result to an edge as the `revision_mismatch` property
#   3. The frontend shows a warning icon on mismatched edges - do NOT block
#      traversal on a mismatch.
#
# NEVER:
#   - Pass more than 6 digits to Comtrade `cmdCode`
#   - Pass ISO2 strings as `reporterCode` - always convert via
#     get_comtrade_reporter_code()
#   - Surface partnerCode 0 or 899 as "countries" - these are aggregate rows
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)


# ===========================================================================
# SECTION 1 - Comtrade numeric <-> ISO2 mapping
# ===========================================================================

ISO2_TO_COMTRADE: dict[str, int] = {
    "US": 842, "CN": 156, "IN": 356, "TW": 490, "JP": 392, "DE": 276,
    "KR": 410, "VN": 704, "GB": 826, "FR": 251, "NL": 528, "SG": 702,
    "MY": 458, "TH": 764, "ID": 360, "MX": 484, "BR": 76,  "AU": 36,
    "CA": 124, "CH": 756, "SE": 752, "IT": 380, "ES": 724, "PL": 616,
    "CZ": 203, "HU": 348, "RO": 642, "SA": 682, "AE": 784, "IL": 376,
    "ZA": 710, "NG": 566, "EG": 818, "PK": 586, "BD": 50,  "LK": 144,
    "MM": 104, "PH": 608, "CL": 152, "CO": 170,
    # Extended — covers the majority of Comtrade partner codes
    "AT": 40,  "BE": 56,  "BG": 100, "BY": 112, "KH": 116, "HR": 191,
    "CY": 196, "DK": 208, "EE": 233, "FI": 246, "GR": 300, "HK": 344,
    "IS": 352, "IE": 372, "JO": 400, "KE": 404, "KG": 417, "LV": 428,
    "LT": 440, "LU": 442, "MO": 446, "MT": 470, "MA": 504, "NZ": 554,
    "NO": 579, "PA": 591, "PE": 604, "PT": 620, "RU": 643, "RS": 688,
    "SK": 703, "SI": 705, "TN": 788, "TR": 792, "UA": 804, "UY": 858,
    "CR": 188, "DO": 214, "PY": 600, "AR": 32,  "OM": 512, "QA": 634,
    "KW": 414, "KZ": 398, "AO": 24,  "KE": 404, "SN": 686, "TZ": 834,
}

COMTRADE_TO_ISO2: dict[int, str] = {v: k for k, v in ISO2_TO_COMTRADE.items()}


def get_comtrade_reporter_code(iso2: str) -> int | None:
    """Convert an ISO2 country code to its UN Comtrade numeric reporter code.

    Args:
        iso2: Two-letter ISO 3166-1 country code (e.g. ``"US"``).

    Returns:
        The Comtrade numeric reporter code, or ``None`` if the country is
        not in ISO2_TO_COMTRADE. Callers must fall back (e.g. to an empty
        supplier list) when ``None`` is returned - never raise.
    """
    if not iso2:
        return None
    code = ISO2_TO_COMTRADE.get(iso2.upper())
    if code is None:
        logger.warning("Unknown ISO2 country code for Comtrade: %r", iso2)
    return code


def get_iso2_from_comtrade(numeric: int) -> str | None:
    """Convert a Comtrade numeric country code back to an ISO2 code.

    Used when parsing Comtrade API responses before storing nodes in Neo4j.
    Returns ``None`` for aggregate / "not elsewhere specified" codes that
    are not present in the reverse map.
    """
    if numeric is None:
        return None
    try:
        return COMTRADE_TO_ISO2.get(int(numeric))
    except (TypeError, ValueError):
        return None


# ===========================================================================
# SECTION 2 - HS revision handling
# ===========================================================================

HS_REVISION_YEARS: dict[str, str] = {
    "comtrade_2023": "H6",
    "comtrade_2022": "H6",
    "comtrade_2021": "H5",
    "comtrade_2020": "H5",
    "oec": "H5",
    "wits": "H5",
    "scraper": "H5",
    "mock": "H5",
}


def check_revision_mismatch(source_revision: str, target_revision: str) -> dict:
    """Detect whether two data sources use different HS revisions.

    Args:
        source_revision: HS revision string of the source edge
            (e.g. ``"H5"`` or ``"H6"``).
        target_revision: HS revision string of the target edge.

    Returns:
        ``{"mismatch": bool, "warning": str | None}``.

        The caller attaches the result as the ``revision_mismatch`` property
        on a Neo4j edge. The frontend renders a warning icon; traversal is
        never blocked by a mismatch.
    """
    s = (source_revision or "").strip().upper()
    t = (target_revision or "").strip().upper()
    if not s or not t or s == t:
        return {"mismatch": False, "warning": None}
    return {
        "mismatch": True,
        "warning": f"HS revision mismatch: {s} vs {t}",
    }


# ===========================================================================
# SECTION 3 - Comtrade query builder & response parser
# ===========================================================================


def normalize_to_hs6(code: str | None) -> str:
    """Return the canonical 6-digit HS code for any raw input.

    Strips non-digits and truncates to 6 characters. Pads shorter inputs
    with leading zeros. Returns the empty string for ``None``/empty input.
    """
    if not code:
        return ""
    digits = re.sub(r"\D", "", str(code))
    if not digits:
        return ""
    if len(digits) < 6:
        return digits.zfill(6)
    return digits[:6]


def build_comtrade_params(
    importer_iso2: str,
    hs6: str,
    year: int = 2022,
    flow: str = "M",
) -> dict | None:
    """Build the full Comtrade v1 params dict for a trade-flow query.

    Args:
        importer_iso2: ISO2 of the importing country (e.g. ``"IN"``).
        hs6: 6-digit HS code. Longer inputs are truncated.
        year: Reporting year, default ``2022``.
        flow: ``"M"`` for imports, ``"X"`` for exports. Default imports.

    Returns:
        A params dict ready to pass to ``httpx.get(..., params=...)``:

            {
              "reporterCode": 356,
              "cmdCode": "381800",
              "flowCode": "M",
              "period": "2022",
              "maxRecords": "500",
              "format": "JSON",
            }

        Returns ``None`` when the importer ISO2 is not in
        ISO2_TO_COMTRADE -- caller must fall back to an empty result
        (never mock data, never raise).
    """
    reporter = get_comtrade_reporter_code(importer_iso2)
    if reporter is None:
        return None
    canonical_hs6 = normalize_to_hs6(hs6)
    if not canonical_hs6:
        logger.warning("build_comtrade_params: empty HS6 after normalization (%r)", hs6)
        return None
    params = {
        "reporterCode": reporter,
        "cmdCode": canonical_hs6,
        "flowCode": flow.upper(),
        "period": str(year),
        "maxRecords": "500",
        "format": "JSON",
    }
    logger.debug("Built Comtrade params: %s", params)
    return params


_AGGREGATE_PARTNER_CODES = {0, 472, 899}


def parse_comtrade_response(response_data: dict) -> list[dict]:
    """Parse a raw UN Comtrade JSON response into clean supplier rows.

    Filters out:
      - partnerCode ``0``   (world total rows)
      - partnerCode ``472`` (other Asia n.e.s.)
      - partnerCode ``899`` (areas n.e.s.)
      - rows where ``primaryValue`` is ``None`` or ``0``

    Converts ``partnerCode`` (int) to ISO2 via ``get_iso2_from_comtrade()``.
    If the partner code is unknown, the row is kept but ``country_code`` is
    set to ``"XX"`` and ``country_name`` retains ``partnerDesc`` as-is.

    Returns up to the top 10 rows sorted by ``volume_usd`` descending.
    """
    rows = (response_data or {}).get("data") or []
    out: list[dict] = []
    for row in rows:
        partner_code = row.get("partnerCode")
        try:
            partner_int = int(partner_code) if partner_code is not None else None
        except (TypeError, ValueError):
            partner_int = None
        if partner_int in _AGGREGATE_PARTNER_CODES:
            continue

        primary = row.get("primaryValue")
        try:
            volume = float(primary) if primary is not None else 0.0
        except (TypeError, ValueError):
            volume = 0.0
        if volume <= 0:
            continue

        iso2 = get_iso2_from_comtrade(partner_int) if partner_int is not None else None
        country_name = row.get("partnerDesc") or iso2 or "Unknown"
        country_code = iso2 or "XX"

        hs6 = normalize_to_hs6(row.get("cmdCode"))
        period = row.get("period") or row.get("refYear") or 2023
        try:
            year = int(str(period)[:4])
        except (TypeError, ValueError):
            year = 2023

        out.append({
            "country_code": country_code,
            "country_name": country_name,
            "volume_usd": volume,
            "hs6": hs6,
            "year": year,
            "raw_partner_code": partner_int,
        })

    out.sort(key=lambda r: r["volume_usd"], reverse=True)
    return out[:10]


# ===========================================================================
# SECTION 4 - Edge metadata builder
# ===========================================================================


def build_edge_metadata(
    raw_code: str,
    source_country_iso2: str,
    data_source: str = "mock",
) -> dict[str, Any]:
    """Build the standard metadata dict attached to every Neo4j edge.

    Enforces that every edge in the graph has the same property shape,
    so downstream consumers (UI, analytics) can rely on it.

    Returns:
        {
          "raw_code": <as received>,
          "hs6": <canonical 6 digits>,
          "hs_revision": <per HS_REVISION_YEARS[data_source], default "H5">,
          "source_country": <ISO2 uppercase>,
          "revision_mismatch": False   # flipped by check_revision_mismatch()
                                        # when two edges are compared
        }
    """
    return {
        "raw_code": raw_code,
        "hs6": normalize_to_hs6(raw_code),
        "hs_revision": HS_REVISION_YEARS.get(data_source, "H5"),
        "source_country": (source_country_iso2 or "").upper(),
        "revision_mismatch": False,
    }
