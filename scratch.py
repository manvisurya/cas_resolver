import requests

resp = requests.get(
    "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/acetone/synonyms/JSON",
    timeout=10,
)
print(resp.status_code)
print(resp.json())