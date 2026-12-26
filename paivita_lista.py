# Mökkilistan päivitys. Mökkivahti ajaa tämän joka aamu.
# 1. Lisää uudet kelpaavat kohteet tiedostosta (JSON-lista) kohteet.json-tiedostoon.
# 2. Poistaa kohteet, joiden ilmoitus on poistunut (404/410 tai ohjaus pois kohdesivulta).
# 3. Tarkistaa jokaisen kohteen tiet kerran kiinteistörajoista (tiet.py) ja pudottaa kohteet, joiden tontin poikki
#    kulkee tie. Tulos jää kohteen tie-kenttään. Muut kuin selvät tulokset tulostetaan katsottaviksi (katso_kartasta).
# 4. Päivittää paivitetty-päivämäärän.
# Käyttö: python3 paivita_lista.py [uudet.json]
# Uuden kohteen kentät: osoite, kunta, hinta, vesi ("meri" tai järven nimi), ha (järven koko tai null),
# tontti (m²), ala (mökin asuinala m²), url. lisatty ja pisteet täydennetään tarvittaessa.
# Pisteitä varten kohteella voi olla myös rantaviiva (m), suunta, sauna ja kunto, ks. pisteet.py.
# Puuttuva tieto saa saman puuttuvan tiedon pisteen kuin luokittelutaulukossa.
import json, os, subprocess, sys, time, datetime, urllib.request, urllib.error
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pisteet import pisteet
try:
    import shapely, pyproj
except ImportError:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "shapely", "pyproj"], check=True)
from tiet import tarkista

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/129 Safari/537.36", "Accept-Language": "fi-FI,fi"}
TANAAN = datetime.datetime.now(ZoneInfo("Europe/Helsinki")).date().isoformat()


def voimassa(url):
    """True, jos ilmoitus on yhä myynnissä. Epäselvissä tapauksissa (verkkovirhe) kohde säilyy."""
    for t in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30)
            loppu = r.geturl()
            if "etuovi.com" in url and "/kohde/" not in loppu:
                return False
            if "oikotie.fi" in url and url.rstrip("/").split("/")[-1] not in loppu:
                return False
            return True
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return False
            time.sleep(5 + 5 * t)
        except Exception:
            time.sleep(5 + 5 * t)
    return True


def avain(k):
    return k["url"].rstrip("/").split("/")[-1]


D = json.load(open("kohteet.json", encoding="utf-8"))
vanhat = {avain(k) for k in D["kohteet"]}
lisatyt = []
if len(sys.argv) > 1:
    for k in json.load(open(sys.argv[1], encoding="utf-8")):
        if avain(k) in vanhat:
            continue
        k.setdefault("lisatty", TANAAN)
        if k.get("pisteet") is None:
            k["pisteet"] = round(pisteet(k), 1)
        D["kohteet"].append(k); vanhat.add(avain(k)); lisatyt.append(k["osoite"])

pois = []
# Lopen Loppijärvi ei kelpaa koskaan, vaikka kohde olisi tullut listalle muuta kautta
for k in list(D["kohteet"]):
    if "loppijärv" in str(k.get("vesi", "")).lower():
        D["kohteet"].remove(k); pois.append(f'{k["osoite"]}, {k["kunta"]} (Loppijärvi)')
for k in list(D["kohteet"]):
    if not voimassa(k["url"]):
        D["kohteet"].remove(k); pois.append(f'{k["osoite"]}, {k["kunta"]}')
    time.sleep(1)

# Kohde, jonka tietarkistus ei onnistu, tarkistetaan uudelleen joka aamu, kunnes tie-kenttä on kirjattu
katso = []
for k in list(D["kohteet"]):
    if k.get("tie"):
        continue
    try:
        t = tarkista(k["url"])
    except Exception as e:
        t = dict(tulos="EI TIETOA", syy=str(e))
    if t["tulos"] == "POIKKI":
        D["kohteet"].remove(k); pois.append(f'{k["osoite"]}, {k["kunta"]} (tie tontin poikki)')
        lisatyt = [o for o in lisatyt if o != k["osoite"]]
    elif t["tulos"] == "EI TIETÄ":
        k["tie"] = "ei tietä"
    else:
        katso.append(dict(osoite=k["osoite"], url=k["url"], **t))

D["paivitetty"] = TANAAN
json.dump(D, open("kohteet.json", "w", encoding="utf-8"), ensure_ascii=False)
print(json.dumps({"lisatty": lisatyt, "poistettu": pois, "katso_kartasta": katso, "kohteita": len(D["kohteet"])}, ensure_ascii=False))
