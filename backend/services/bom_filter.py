"""BOM (Bill of Materials) filter.

Three gates:
1. Chapter rule — HS2 of the candidate must be a valid upstream chapter for
   the product HS2, according to `data/bom_rules.json`. If not, pruned.
2. Base embedding similarity — cosine similarity between the candidate and
   product HS6 descriptions using all-MiniLM-L6-v2.
3. Context score — average similarity between the candidate and every
   upstream chapter's centroid description. The combined score is
   `0.4 * base + 0.6 * context`.

The sentence-transformer model loads **once** at module import time. All
HS6 description embeddings are pre-computed and held in a dict.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np

from ..config import settings

logger = logging.getLogger(__name__)

_DATA_DIR = Path(__file__).parent.parent / "data"

# ---------- Lazy model & index ----------

_MODEL = None
_EMBEDDINGS: dict[str, np.ndarray] = {}
_DESCRIPTIONS: dict[str, dict[str, str]] = {}
_CHAPTER_CENTROIDS: dict[str, np.ndarray] = {}
_BOM_RULES: dict[str, list[str]] = {}

_LOADED = False


def _cos(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b)) or 1e-9
    return float(np.dot(a, b) / denom)


def load_model_and_embeddings() -> None:
    """Load all-MiniLM-L6-v2 and pre-compute every HS6 embedding.

    Called once from the FastAPI lifespan. Safe to call multiple times.
    """
    global _MODEL, _EMBEDDINGS, _DESCRIPTIONS, _CHAPTER_CENTROIDS, _BOM_RULES, _LOADED
    if _LOADED:
        return

    # Load BOM rules (pure JSON — always succeeds if file present).
    rules_path = _DATA_DIR / "bom_rules.json"
    try:
        with rules_path.open() as f:
            _BOM_RULES = json.load(f)
    except Exception as exc:
        logger.warning("Failed to load %s: %s", rules_path, exc)
        _BOM_RULES = {}

    # Load descriptions.
    desc_path = _DATA_DIR / "hs_descriptions.json"
    try:
        with desc_path.open() as f:
            rows: list[dict[str, str]] = json.load(f)
        for r in rows:
            _DESCRIPTIONS[r["hs6"]] = r
    except Exception as exc:
        logger.warning("Failed to load %s: %s", desc_path, exc)
        _DESCRIPTIONS = {}

    # Load the sentence-transformer.
    try:
        from sentence_transformers import SentenceTransformer  # heavy import, local

        _MODEL = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("BOM embedding model loaded (all-MiniLM-L6-v2)")
    except Exception as exc:
        _MODEL = None
        logger.warning(
            "sentence-transformers model failed to load (%s); "
            "BOM scoring will fall back to chapter+heuristic.",
            exc,
        )

    # Pre-compute HS6 embeddings.
    if _MODEL is not None and _DESCRIPTIONS:
        try:
            codes = list(_DESCRIPTIONS.keys())
            texts = [
                f"{_DESCRIPTIONS[c]['description']} ({_DESCRIPTIONS[c].get('chapter_desc','')})"
                for c in codes
            ]
            vectors = _MODEL.encode(texts, batch_size=64, show_progress_bar=False)
            for code, vec in zip(codes, vectors):
                _EMBEDDINGS[code] = np.asarray(vec, dtype=np.float32)
            # Chapter centroids
            chapters: dict[str, list[np.ndarray]] = {}
            for code, vec in _EMBEDDINGS.items():
                ch = code[:2]
                chapters.setdefault(ch, []).append(vec)
            for ch, vecs in chapters.items():
                _CHAPTER_CENTROIDS[ch] = np.mean(np.stack(vecs), axis=0)
            logger.info(
                "Pre-computed %d HS6 embeddings across %d chapters",
                len(_EMBEDDINGS), len(_CHAPTER_CENTROIDS),
            )
        except Exception as exc:
            logger.warning("Embedding pre-compute failed: %s", exc)

    _LOADED = True


def _describe(hs6: str) -> str:
    entry = _DESCRIPTIONS.get(hs6)
    if entry:
        return f"{entry['description']} ({entry.get('chapter_desc','')})"
    return f"HS{hs6}"


def _get_embedding(hs6: str) -> np.ndarray | None:
    vec = _EMBEDDINGS.get(hs6)
    if vec is not None:
        return vec
    if _MODEL is None:
        return None
    try:
        v = _MODEL.encode([_describe(hs6)])[0]
        arr = np.asarray(v, dtype=np.float32)
        _EMBEDDINGS[hs6] = arr
        return arr
    except Exception as exc:
        logger.warning("Ad-hoc embedding failed for %s: %s", hs6, exc)
        return None


def _confidence_bucket(score: float) -> str:
    if score >= 0.65:
        return "high"
    if score >= settings.BOM_THRESHOLD:
        return "medium"
    return "low"


def bom_score(product_hs6: str, candidate_hs6: str) -> dict[str, Any]:
    """Score whether `candidate_hs6` is a plausible upstream input for `product_hs6`.

    Returns: {score, include, confidence, reason}
    """
    product_hs6 = (product_hs6 or "").strip()
    candidate_hs6 = (candidate_hs6 or "").strip()
    if not product_hs6 or not candidate_hs6:
        return {
            "score": 0.0,
            "include": False,
            "confidence": "low",
            "reason": "missing_hs6",
        }

    p_chap = product_hs6[:2]
    c_chap = candidate_hs6[:2]

    # Gate 1: chapter rule
    allowed = _BOM_RULES.get(p_chap)
    if allowed is not None and c_chap not in allowed:
        return {
            "score": 0.0,
            "include": False,
            "confidence": "low",
            "direction_penalty": 0.0,
            "direction_flag": False,
            "reason": "chapter_pruned",
        }

    # Directional penalty: finished goods (higher chapter) must not appear
    # as upstream of raw materials (lower chapter). Steel (72) cannot be
    # upstream of iron ore (26) because 72 >= 26.
    try:
        product_chapter_int = int(p_chap)
        candidate_chapter_int = int(c_chap)
        direction_penalty = 0.3 if candidate_chapter_int >= product_chapter_int else 0.0
    except ValueError:
        direction_penalty = 0.0
    direction_flag = direction_penalty > 0

    # Gate 2+3: embedding similarity.
    p_vec = _get_embedding(product_hs6)
    c_vec = _get_embedding(candidate_hs6)
    if p_vec is None or c_vec is None:
        # Fallback heuristic: same chapter + allowed => medium confidence.
        heuristic = 0.55 if (allowed is None or c_chap in allowed) else 0.3
        final = heuristic - direction_penalty
        include = final >= settings.BOM_THRESHOLD
        return {
            "score": round(final, 4),
            "include": bool(include),
            "confidence": _confidence_bucket(final),
            "direction_penalty": direction_penalty,
            "direction_flag": direction_flag,
            "reason": (
                "direction_penalised" if direction_flag and not include
                else ("below_threshold" if not include else "heuristic_no_embedding")
            ),
        }

    base_sim = max(0.0, _cos(p_vec, c_vec))

    # Context similarity — mean sim to each allowed upstream chapter centroid.
    context_chapters = allowed or list(_CHAPTER_CENTROIDS.keys())
    sims = []
    for ch in context_chapters:
        centroid = _CHAPTER_CENTROIDS.get(ch)
        if centroid is not None:
            sims.append(max(0.0, _cos(c_vec, centroid)))
    context_sim = float(np.mean(sims)) if sims else base_sim

    base_score = 0.4 * base_sim + 0.6 * context_sim
    final_score = base_score - direction_penalty
    include = final_score >= settings.BOM_THRESHOLD
    if include:
        reason = "scored"
    elif direction_flag:
        reason = "direction_penalised"
    else:
        reason = "below_threshold"
    return {
        "score": round(final_score, 4),
        "base_sim": round(base_sim, 4),
        "context_sim": round(context_sim, 4),
        "include": bool(include),
        "confidence": _confidence_bucket(final_score),
        "direction_penalty": direction_penalty,
        "direction_flag": direction_flag,
        "reason": reason,
    }


# ===========================================================================
# Upstream candidate filter with cycle detection
# ===========================================================================


def filter_upstream_candidates(
    product_hs6: str,
    candidate_hs6_list: list[str],
    visited_hs: set[str],
) -> dict[str, list[dict]]:
    """Score a list of candidate upstream HS6 codes for a product HS6.

    Applies both BOM scoring and path-based cycle detection so that an
    HS6 already seen in the current traversal path is never re-expanded.

    Args:
        product_hs6: HS6 of the product being sourced at the current tier.
        candidate_hs6_list: candidate upstream HS6 codes (typically drawn
            from the allowed chapters in ``bom_rules.json`` and the WCO
            HS6 description catalogue).
        visited_hs: set of HS6 codes already seen in this traversal path.
            Prevents cycles like Cars -> Steel -> Cars.

    For each candidate:
      1. If the candidate is in ``visited_hs`` -> pruned,
         ``reason="cycle_detected"``.
      2. Else run :func:`bom_score`.
      3. If ``score.include`` is False -> pruned, using the score's reason
         (one of ``"chapter_pruned" | "below_threshold" | "direction_penalised"``).
      4. If True -> accepted.

    Returns:
        ``{"accepted": [...], "pruned": [...]}`` where each row is a dict
        with ``{hs6, score, direction_penalty, direction_flag, reason}``.
    """
    accepted: list[dict] = []
    pruned: list[dict] = []
    product = normalize_hs6_or_empty(product_hs6)

    for raw_candidate in candidate_hs6_list or []:
        candidate = normalize_hs6_or_empty(raw_candidate)
        if not candidate:
            continue

        if candidate in visited_hs:
            logger.debug("cycle_detected: %s already in visited_hs path", candidate)
            pruned.append({
                "hs6": candidate,
                "score": 0.0,
                "direction_penalty": 0.0,
                "direction_flag": False,
                "reason": "cycle_detected",
            })
            continue

        score_info = bom_score(product, candidate)
        row = {
            "hs6": candidate,
            "score": float(score_info.get("score", 0.0)),
            "direction_penalty": float(score_info.get("direction_penalty", 0.0)),
            "direction_flag": bool(score_info.get("direction_flag", False)),
            "reason": score_info.get("reason", "below_threshold"),
        }
        if score_info.get("include"):
            row["reason"] = "passed"
            accepted.append(row)
        else:
            # Normalise to one of the allowed pruning reasons.
            if row["reason"] not in (
                "chapter_pruned", "below_threshold", "direction_penalised",
            ):
                row["reason"] = "below_threshold"
            pruned.append(row)

    return {"accepted": accepted, "pruned": pruned}


def normalize_hs6_or_empty(code: str | None) -> str:
    """Tiny local helper that mirrors hsn_normalizer.normalize_to_hs6 without
    introducing an import cycle when this module is imported early.
    """
    if not code:
        return ""
    import re as _re
    digits = _re.sub(r"\D", "", str(code))
    if not digits:
        return ""
    return digits.zfill(6) if len(digits) < 6 else digits[:6]
