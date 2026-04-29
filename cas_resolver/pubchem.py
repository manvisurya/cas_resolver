import requests

def resolve(name):
    url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{name}/synonyms/JSON"
    resp = requests.get(url, timeout=10)
    return resp.json()