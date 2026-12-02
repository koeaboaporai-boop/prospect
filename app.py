"""Prospector BR (Python/Flask): busca empresas por UF/município e extrai e-mails e WhatsApp públicos."""
import os, re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin
import requests
from flask import Flask, request, jsonify, send_file

app = Flask(__name__)
HERE = os.path.dirname(os.path.abspath(__file__))

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*\.[a-zA-Z]{2,}")
WA_RE = re.compile(r"(?:wa\.me/|api\.whatsapp\.com/send/?\?phone=|whatsapp://send\?phone=)(\+?\d{10,15})", re.I)
MAILTO_RE = re.compile(r"mailto:([^\"'?\s>]+)", re.I)
BAD_EXT = re.compile(r"\.(png|jpe?g|gif|webp|svg|css|js|woff2?|ico)$", re.I)
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ProspectorBR/1.0)"}


def get_html(url, timeout=4.5):
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        if r.ok and "text/html" in r.headers.get("content-type", ""):
            return r.text[:600_000]
    except requests.RequestException:
        pass
    return ""


def extract(html):
    html = re.sub(r"&#64;|\[at\]|\(at\)", "@", html, flags=re.I)
    emails = {m.lower() for m in MAILTO_RE.findall(html)}
    emails |= {m.lower() for m in EMAIL_RE.findall(html) if not BAD_EXT.search(m)}
    whats = {re.sub(r"\D", "", m) for m in WA_RE.findall(html)}
    return emails, whats


def scrape_site(site):
    if not site:
        return [], []
    urls = [site, urljoin(site, "/contato"), urljoin(site, "/contact")]
    emails, whats = set(), set()
    for html in map(get_html, urls):
        e, w = extract(html)
        emails |= e
        whats |= w
    return sorted(emails)[:5], sorted(whats)[:3]


def phone_to_whats(phone):
    d = re.sub(r"\D", "", phone or "")
    return "55" + d if re.fullmatch(r"\d{2}9\d{8}", d) else None


def montar(nome, endereco, telefone, site, maps, uf, municipio):
    emails, whats = scrape_site(site)
    prov = phone_to_whats(telefone)
    if prov and prov not in whats:
        whats.append(prov) if isinstance(whats, list) else whats.append(prov)
    return {"nome": nome, "endereco": endereco, "telefone": telefone, "site": site,
            "maps": maps, "emails": emails, "whatsapp": list(whats), "uf": uf, "municipio": municipio}


def fonte_maps(termo, municipio, uf, token):
    r = requests.post(
        "https://places.googleapis.com/v1/places:searchText",
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": os.environ["GOOGLE_API_KEY"],
            "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.nationalPhoneNumber,"
                                "places.websiteUri,places.googleMapsUri,nextPageToken",
        },
        json={"textQuery": f"{termo} em {municipio}, {uf}, Brasil", "languageCode": "pt-BR",
              "regionCode": "BR", "pageSize": 20, **({"pageToken": token} if token else {})},
        timeout=20,
    )
    data = r.json()
    if not r.ok:
        raise RuntimeError(data.get("error", {}).get("message", "Erro na API do Google"))
    places = data.get("places", [])
    with ThreadPoolExecutor(10) as ex:
        res = list(ex.map(lambda p: montar(
            p.get("displayName", {}).get("text", ""), p.get("formattedAddress", ""),
            p.get("nationalPhoneNumber", ""), p.get("websiteUri", ""), p.get("googleMapsUri", ""),
            uf, municipio), places))
    return res, data.get("nextPageToken")


def fonte_web(termo, municipio, uf, token):
    key = os.environ.get("SERPAPI_KEY")
    if not key:
        raise RuntimeError("SERPAPI_KEY não configurada (necessária para a busca web)")
    start = int(token or 0)
    r = requests.get("https://serpapi.com/search.json", timeout=20, params={
        "engine": "google", "q": f"{termo} {municipio} {uf} contato e-mail", "hl": "pt-br",
        "gl": "br", "num": 20, "start": start, "api_key": key})
    data = r.json()
    if not r.ok or "error" in data:
        raise RuntimeError(data.get("error", "Erro no SerpAPI"))
    orgs = data.get("organic_results", [])
    with ThreadPoolExecutor(10) as ex:
        res = list(ex.map(lambda o: montar(o.get("title", ""), o.get("snippet", ""), "",
                                           o.get("link", ""), o.get("link", ""), uf, municipio), orgs))
    return res, (str(start + 20) if orgs else None)


@app.get("/")
def index():
    return send_file(os.path.join(HERE, "index.html"))


@app.post("/api/buscar")
def buscar():
    senha = os.environ.get("APP_PASSWORD")
    if senha and request.headers.get("x-senha") != senha:
        return jsonify(erro="Senha incorreta"), 401
    b = request.get_json(silent=True) or {}
    termo, municipio, uf = b.get("termo"), b.get("municipio"), b.get("uf")
    if not (termo and municipio and uf):
        return jsonify(erro="Informe termo, município e estado"), 400
    try:
        if b.get("fonte") == "web":
            res, prox = fonte_web(termo, municipio, uf, b.get("pageToken"))
        else:
            if not os.environ.get("GOOGLE_API_KEY"):
                return jsonify(erro="GOOGLE_API_KEY não configurada"), 500
            res, prox = fonte_maps(termo, municipio, uf, b.get("pageToken"))
    except Exception as e:
        return jsonify(erro=str(e)), 502
    return jsonify(resultados=res, proximo=prox)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
