"""Monetization hooks -- STUBS, per the house packaging standard.

These exist so a later paid product built on this engine (charter
Path 1, activation deferred until after May 2027) has the seams it
needs. In Phase 1 both are no-ops: no network, no key validation, no
behaviour change.
"""

from __future__ import annotations


def check_license_key(license_key: str | None = None) -> bool:
    """STUB: license-key check hook. Always returns True in Phase 1."""
    return True


def check_for_updates(current_version: str | None = None) -> None:
    """STUB: update-check hook. Does nothing (and no network) in Phase 1."""
    return None
