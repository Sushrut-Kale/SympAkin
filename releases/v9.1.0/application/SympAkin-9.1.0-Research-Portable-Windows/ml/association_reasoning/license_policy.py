"""Strict License Inheritance & Isolation Guard for V5.0-B Association Reasoning (Section 13)."""

from __future__ import annotations

ALLOWED_PROFILES = ("unrestricted", "research_only")
FORBIDDEN_PROFILES = ("unverified_quarantine", "restricted_blocked")


def validate_license_profile(profile: str) -> str:
    p = str(profile or "").strip().lower()
    if p not in ALLOWED_PROFILES:
        raise ValueError(f"Unsupported or quarantined license_profile '{profile}'. Allowed: {ALLOWED_PROFILES}")
    return p


def is_edge_permitted(edge_license: str, requested_profile: str) -> bool:
    el = str(edge_license or "").strip().lower()
    rp = validate_license_profile(requested_profile)
    if el in FORBIDDEN_PROFILES:
        return False
    if rp == "unrestricted":
        return el == "unrestricted"
    return el in ("unrestricted", "research_only")
