"""Strict License Inheritance & Isolation Guard Across All V5.0-D Engines (Section 45)."""

from __future__ import annotations

ALLOWED_SESSION_LICENSES = frozenset({"unrestricted", "research_only"})
BLOCKED_LICENSES = frozenset({"unverified_quarantine", "proprietary", "restricted_unknown"})


def validate_session_license(license_profile: str) -> str:
    lp = str(license_profile or "").strip().lower()
    if lp in BLOCKED_LICENSES or lp not in ALLOWED_SESSION_LICENSES:
        raise PermissionError(f"Blocked or invalid license profile: '{license_profile}'")
    return lp


def is_artifact_permitted(session_license: str, artifact_license: str) -> tuple[bool, str]:
    s_lic = validate_session_license(session_license)
    a_lic = str(artifact_license or "").strip().lower()
    if a_lic in BLOCKED_LICENSES or a_lic not in ALLOWED_SESSION_LICENSES:
        return False, f"BLOCKED_ARTIFACT_LICENSE:{a_lic}"
    if s_lic == "unrestricted" and a_lic != "unrestricted":
        return False, f"RESEARCH_ONLY_BLOCKED_IN_UNRESTRICTED_SESSION:{a_lic}"
    return True, "PERMITTED"
