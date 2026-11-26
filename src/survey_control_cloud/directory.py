"""Read access to the Tidal Datum Directory seed data (Layer 3).

The seed entries ship in ``tidal_datum_directory/entries.seed.json`` at
the repo root. Every numeric separation in the seed is null and marked
unverified; this loader preserves that and refuses to hand a consumer
an unverified separation as if it were a value.
"""

from __future__ import annotations

import json
from pathlib import Path

from .errors import UnsourcedSeparationError


def default_seed_path() -> Path:
    """Path to the seed file in a repo checkout (src layout aware)."""
    here = Path(__file__).resolve()
    search_roots = list(here.parents) + [Path.cwd(), *Path.cwd().parents]
    for parent in search_roots:
        candidate = parent / "tidal_datum_directory" / "entries.seed.json"
        if candidate.exists():
            return candidate
    return here.parents[2] / "tidal_datum_directory" / "entries.seed.json"


def load_entries(path=None) -> list[dict]:
    seed = Path(path) if path is not None else default_seed_path()
    with open(seed, encoding="utf-8") as handle:
        payload = json.load(handle)
    return payload["entries"]


def default_entries_path() -> Path:
    """Path to the current (v0.2.0) entries file in a repo checkout."""
    seed = default_seed_path()
    candidate = seed.parent / "entries.v0.2.0.json"
    if candidate.exists():
        return candidate
    return seed


def load_current_entries(path=None) -> list[dict]:
    """Entries from the current directory release (v0.2.0 by default).

    In v0.2.0 the NAVD88 relationships are verified from NOAA CO-OPS
    datum records; the NAD83 ellipsoid relationships remain unverified
    and are still refused by :func:`require_sourced_relationship`.
    """
    target = Path(path) if path is not None else default_entries_path()
    with open(target, encoding="utf-8") as handle:
        payload = json.load(handle)
    return payload["entries"]


def find_entry(entries: list[dict], station_id: str) -> dict | None:
    for entry in entries:
        stations = [s["station_id"] for s in entry.get("defining_stations", [])]
        if str(station_id) in stations:
            return entry
    return None


def sourced_relationships(entry: dict) -> list[dict]:
    """Only relationships that are verified AND carry a numeric value."""
    return [
        rel
        for rel in entry.get("relationships", [])
        if rel.get("verification") == "verified" and rel.get("separation_m") is not None
    ]


def require_sourced_relationship(entry: dict, to_surface: str) -> dict:
    """Return a verified relationship or raise -- never an unverified one."""
    for rel in sourced_relationships(entry):
        if rel.get("to_surface") == to_surface:
            return rel
    raise UnsourcedSeparationError(
        f"entry {entry.get('id')!r} has no verified sourced relationship "
        f"to {to_surface}; its seed values are unverified and must not be "
        "consumed as fact"
    )
