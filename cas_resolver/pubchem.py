"""Scratch: try out PubChem CAS resolution. Throwaway, not part of the package."""
import re
import requests
from urllib.parse import quote

PUBCHEM_BASE = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
CAS_PATTERN = re.compile(r"^\d{2,7}-\d{2}-\d$")
REQUEST_TIMEOUT = 10.0


def is_valid_cas(cas: str) -> bool:
   
    digits = cas.replace("-", "")
    body, check = digits[:-1], int(digits[-1])
    total = sum(int(d) * i for i, d in enumerate(reversed(body), start=1))
    return total % 10 == check


def fetch_synonyms(name: str) -> list[list[str]] | None:

    url = f"{PUBCHEM_BASE}/compound/name/{quote(name)}/synonyms/JSON"
    resp = requests.get(url, timeout=REQUEST_TIMEOUT)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    info = resp.json().get("InformationList", {}).get("Information", [])
    return [item.get("Synonym", []) for item in info]


def resolve(name: str) -> dict:
    """Resolve a single chemical name to a CAS Registry Number."""
    name = name.strip()
    if not name:
        return {"name": name, "cas": None, "status": "error", "note": "empty input"}

    try:
        records = fetch_synonyms(name)
    except Exception as exc:
        return {"name": name, "cas": None, "status": "error", "note": str(exc)}

    if records is None:
        return {"name": name, "cas": None, "status": "not_found", "note": None}

    found: list[str] = []
    for synonyms in records:
        for syn in synonyms:
            if CAS_PATTERN.match(syn) and is_valid_cas(syn):
                if syn not in found:
                    found.append(syn)
                break

    if not found:
        return {"name": name, "cas": None, "status": "not_found", "note": "no CAS in synonyms"}
    if len(found) > 1:
        return {"name": name, "cas": None, "status": "ambiguous",
                "note": f"matched {len(found)} CAS: {', '.join(found)}"}
    return {"name": name, "cas": found[0], "status": "found", "note": None}


if __name__ == "__main__":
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
    for name in test_names:
        result = resolve(name)
        print(f"{name!r:30s} → {result}")