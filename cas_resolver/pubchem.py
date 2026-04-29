"""PubChem PUG REST client: resolve a chemical name to a CAS Registry Number."""


from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Final
from urllib.parse import quote

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

PUBCHEM_BASE: Final[str] = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
CAS_PATTERN: Final[re.Pattern[str]] = re.compile(r"^\d{2,7}-\d{2}-\d$")
REQUEST_TIMEOUT: Final[float] = 10.0


@dataclass(frozen=True)
class Resolution:
    """Outcome of a single name → CAS lookup."""

    name: str
    cas: str | None
    status: str  # "found" | "not_found" | "ambiguous" | "error"
    note: str | None = None


class PubChemError(RuntimeError):
    """Raised when PubChem returns a transient server-side error worth retrying."""


def _is_valid_cas(cas: str) -> bool:
    """Verify the CAS check-digit (the last digit)."""
    digits = cas.replace("-", "")
    body, check = digits[:-1], int(digits[-1])
    total = sum(int(d) * i for i, d in enumerate(reversed(body), start=1))
    return total % 10 == check


@retry(
    retry=retry_if_exception_type(
        (requests.Timeout, requests.ConnectionError, PubChemError)
    ),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    stop=stop_after_attempt(4),
    reraise=True,
)
def _fetch_synonyms(
    name: str, session: requests.Session
) -> list[list[str]] | None:
    """Hit PubChem's synonyms endpoint.

    Returns a list of synonym lists (one per matched compound), or None on 404.
    Raises PubChemError on 5xx so tenacity retries.
    """
    url = f"{PUBCHEM_BASE}/compound/name/{quote(name)}/synonyms/JSON"
    resp = session.get(url, timeout=REQUEST_TIMEOUT)

    if resp.status_code == 404:
        return None
    if 500 <= resp.status_code < 600:
        raise PubChemError(f"PubChem {resp.status_code} for {name!r}")
    resp.raise_for_status()

    info = resp.json().get("InformationList", {}).get("Information", [])
    return [item.get("Synonym", []) for item in info]


def resolve(name: str, session: requests.Session | None = None) -> Resolution:
    """Resolve a single chemical name to a CAS Registry Number.

    Returns a Resolution whose status is one of:
      - "found"      : exactly one valid CAS was extracted
      - "not_found"  : no CID in PubChem, or no CAS in the synonyms
      - "ambiguous"  : multiple distinct CAS numbers matched the name
      - "error"      : transient failure that survived all retries, or empty input
    """
    name = name.strip()
    if not name:
        return Resolution(name=name, cas=None, status="error", note="empty input")

    sess = session or requests.Session()
    try:
        records = _fetch_synonyms(name, sess)
    except Exception as exc:  
        logger.exception("PubChem lookup failed for %r", name)
        return Resolution(name=name, cas=None, status="error", note=str(exc))

    if records is None:
        return Resolution(name=name, cas=None, status="not_found")

   
    found: list[str] = []
    for synonyms in records:
        for syn in synonyms:
            if CAS_PATTERN.match(syn) and _is_valid_cas(syn):
                if syn not in found:
                    found.append(syn)
                break  # first valid CAS per record is enough

    if not found:
        return Resolution(
            name=name,
            cas=None,
            status="not_found",
            note="no CAS in synonyms",
        )
    if len(found) > 1:
        return Resolution(
            name=name,
            cas=None,
            status="ambiguous",
            note=f"matched {len(found)} CAS: {', '.join(found)}",
        )
    return Resolution(name=name, cas=found[0], status="found")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    test_names = [
        "Acetone",            
        "Toluene",            
        "m-cresol",           
        "Cresol",             
        "Sodium bicarbonate", 
        "asdfghjkl",          
        "  Acetone  ",        
        "",                   
    ]
    with requests.Session() as session:
        for name in test_names:
            result = resolve(name, session=session)
            print(f"{name!r:25s} → status={result.status:10s} cas={result.cas}")
            if result.note:
                print(f"{'':25s}   note: {result.note}")
