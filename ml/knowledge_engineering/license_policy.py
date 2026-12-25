"""Strict License Inheritance & Profile Isolation Policy (Section 29)."""

from __future__ import annotations

from typing import Iterable

PROFILE_RANK: dict[str, int] = {
    "unrestricted": 0,
    "research_only": 1,
    "unverified_quarantine": 2,
    "restricted_blocked": 3,
}

RANK_TO_PROFILE: dict[int, str] = {v: k for k, v in PROFILE_RANK.items()}

# Source license profile assignment matching V2_FROZEN_2026_12_24 & V4.0-D policy
TIER_BY_INTEGRATED_FOLDER = {
    "unrestricted": "unrestricted",
    "research_only": "research_only",
    "unverified_quarantine": "unverified_quarantine",
}


def combine_license_profiles(profiles: Iterable[str]) -> str:
    """Return the strictest contributing license profile across combined sources."""
    worst = 0
    for p in profiles:
        rank = PROFILE_RANK.get(str(p).strip().lower(), 2)
        if rank > worst:
            worst = rank
    return RANK_TO_PROFILE.get(worst, "unverified_quarantine")


def is_permitted_for_profile(item_profile: str, target_profile: str) -> bool:
    """Enforce zero leakage of research_only or quarantine data into unrestricted exports."""
    r_item = PROFILE_RANK.get(str(item_profile).strip().lower(), 2)
    r_tgt = PROFILE_RANK.get(str(target_profile).strip().lower(), 0)
    return r_item <= r_tgt


def classify_registry_license_profile(
    commercial_status: str | None,
    research_status: str | None,
    download_status: str | None,
    integrated_tier: str | None = None,
) -> str:
    """Classify a canonical source or derived dataset into unrestricted / research_only / unverified_quarantine."""
    if integrated_tier in ("unrestricted", "research_only", "unverified_quarantine"):
        return integrated_tier
    if download_status in ("CREDENTIALING_REQUIRED", "AUTHENTICATION_REQUIRED", "LICENSE_ACCEPTANCE_REQUIRED", "SOURCE_UNAVAILABLE", "MANUAL_ACTION_REQUIRED"):
        return "restricted_blocked"
    comm = str(commercial_status or "").upper()
    res = str(research_status or "").upper()
    if "PERMITTED" in comm and "CONDITION" not in comm and "RESTRICT" not in comm:
        return "unrestricted"
    if "PERMITTED" in res:
        return "research_only"
    return "unverified_quarantine"
