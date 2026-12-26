# Tarkistaa, kulkeeko tie tontin poikki. Vertaa Maanmittauslaitoksen kiinteistörajoja Digiroadin teihin.
# Käyttö: python3 tiet.py <ilmoituksen linkki tai tiedosto.html> [...]   (vaatii: pip install shapely pyproj)
# Tulos kohteittain:
#   POIKKI    tie jakaa palstan kahtia, kohde putoaa
#   REUNALLA  tie päättyy tontille, leikkaa vain kulman tai palstat ovat erillään, katsotaan karttakuvasta
#   EI TIETÄ  yksikään tie ei kulje tontin läpi (oma pihatie, joka päättyy tontille, ei haittaa)
#   EI TIETOA kiinteistötunnusta tai rajoja ei saatu, katsotaan ilmoituksen karttakuvista
import json, os, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pyproj import Transformer
from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/129 Safari/537.36", "Accept-Language": "fi-FI,fi"}
MML = "https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/cp/ows?"
DR = "https://avoinapi.vaylapilvi.fi/vaylatiedot/wfs?"
G = "{http://www.opengis.net/gml/3.2}"
C = "{http://inspire.ec.europa.eu/schemas/cp/4.0}"
TM35 = Transformer.from_crs(4326, 3067, always_xy=True)
OSUUS, NELIOT = 0.05, 300  # pienemmän puolen vähimmäiskoko, jotta tie jakaa tontin selvästi


def hae(u):
    for t in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode("utf-8", "replace")
        except Exception as e:
            virhe = e; time.sleep(3 + 4 * t)
    raise RuntimeError(f"haku epäonnistui: {virhe}")


def laatikko(b):
    return ",".join(str(round(x, 1)) for x in b) + ",EPSG:3067"


def palstat(tunnukset, x, y):
    """Kiinteistöjen palstat. Hakee ilmoituksen pisteen ympäriltä ja laajentaa hakua, kunnes kaikki löytyvät."""
    for r in (300, 1000, 2500, 6000):
        osat, alku = [], 0
        while True:  # palvelin antaa enintään 2000 palstaa kerralla
            for t in range(5):  # palvelin torjuu satunnaisia koordinaatteja, joten laatikkoa siirretään hieman
                q = dict(service="WFS", version="2.0.0", request="GetFeature", typeNames="cp:CadastralParcel", srsName="EPSG:3067",
                         count=2000, startIndex=alku, bbox=laatikko((x - r, y - r, x + r, y + r)))
                try: juuri = ET.fromstring(hae(MML + urllib.parse.urlencode(q))); break
                except ET.ParseError:
                    if t == 4: raise RuntimeError("Maanmittauslaitoksen rajapinta torjui haun")
                    r += 17.3; osat, alku = [], 0; time.sleep(1)
            uudet = list(juuri.iter(C + "CadastralParcel")); osat += uudet; alku += 2000
            if len(uudet) < 2000: break
        out = {}
        for p in osat:
            nimi = p.findtext(C + "label")
            if nimi not in tunnukset: continue
            for pol in p.iter(G + "Polygon"):
                ren = []
                for l in pol.iter(G + "posList"):
                    v = [float(a) for a in l.text.split()]; ren.append(list(zip(v[::2], v[1::2])))
                if ren: out.setdefault(nimi, []).append(Polygon(ren[0], ren[1:]).buffer(0))
        if set(out) == set(tunnukset): return out
    return out


def tiet(b):
    q = dict(service="WFS", version="2.0.0", request="GetFeature", typeNames="digiroad:dr_tielinkki_tielinkin_tyyppi",
             outputFormat="application/json", srsName="EPSG:3067", bbox=laatikko(b))
    out = []
    for f in json.loads(hae(DR + urllib.parse.urlencode(q)))["features"]:
        g = f["geometry"]
        for c in ([g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]):
            out.append((f["properties"].get("tienimi_su") or "nimetön tie", LineString([p[:2] for p in c])))
    return out


def tarkista(lahde):
    h = open(lahde, errors="replace").read() if os.path.exists(lahde) else hae(lahde)
    m = re.search(r'"plotNumber":"([^"]*)"', h) or re.search(r"Kiinteistötunnus.{0,400}?(\d+-\d+-\d+-\d+)", h, re.S)
    k = re.search(r'"geoCode":\{"latitude":([\d.]+),"longitude":([\d.]+)', h) or re.search(r'"latitude":"?([\d.]+)"?,"longitude":"?([\d.]+)', h)
    tun = ["-".join(str(int(o)) for o in t.split("-")) for t in re.findall(r"\d+-\d+-\d+-\d+", m[1])] if m else []
    n = re.search(r'"plotName":"([^"]*)"', h)  # lisäkiinteistöt on joskus merkitty vain nimikenttään muodossa 1:327
    if tun and n:
        tun += ["-".join(tun[0].split("-")[:2]) + f"-{int(a)}-{int(b)}" for a, b in re.findall(r"\b(\d+):(\d+)\b", n[1])]
        tun = list(dict.fromkeys(tun))
    if not tun or not k: return dict(tulos="EI TIETOA", syy="kiinteistötunnus tai sijainti puuttuu ilmoituksesta")
    x, y = TM35.transform(float(k[2]), float(k[1]))
    P = palstat(set(tun), x, y)
    puuttuu = [t for t in tun if t not in P]
    if not P: return dict(tulos="EI TIETOA", syy="rajoja ei löytynyt tunnuksella " + ", ".join(tun))
    # Vierekkäiset palstat yhdistetään, jotta myös rantapalstan ja muun tontin välissä kulkeva tie löytyy.
    ala = unary_union([a for L in P.values() for a in L])
    kaikki = unary_union([ala.buffer(10, join_style=2).buffer(-10, join_style=2), ala])
    lohkot = list(kaikki.geoms) if kaikki.geom_type == "MultiPolygon" else [kaikki]
    koko = kaikki.area
    tulos, tied = "EI TIETÄ", []
    for a in lohkot:
        T = [(n, l) for n, l in tiet(a.buffer(30).bounds) if l.intersection(a).length > 3]
        if not T: continue
        # Umpikuja ei jaa mitään, läpikulkeva tie jakaa.
        osat = sorted((o.area for o in polygonize(unary_union([a.boundary] + [l for _, l in T])) if a.contains(o.representative_point())), reverse=True)
        pienempi = sum(osat[1:])
        selva = pienempi >= NELIOT and pienempi >= OSUUS * a.area
        tulos = "POIKKI" if selva or tulos == "POIKKI" else "REUNALLA"
        tied.append(dict(palsta_m2=round(a.area), osat_m2=[round(o) for o in osat],
                         tiet={n: round(sum(l.intersection(a).length for m2, l in T if m2 == n)) for n in {n for n, _ in T}}))
    if len(lohkot) > 1 and tulos == "EI TIETÄ": tulos = "REUNALLA"  # erilliset palstat, välissä voi olla tie
    if puuttuu and tulos == "EI TIETÄ": return dict(tulos="EI TIETOA", syy="rajat puuttuvat: " + ", ".join(puuttuu))
    return dict(tulos=tulos, palstoja=[round(a.area) for a in lohkot], ala_m2=round(koko), leikkaukset=tied, puuttuvat=puuttuu)


if __name__ == "__main__":
    for l in sys.argv[1:]:
        try: r = tarkista(l)
        except Exception as e: r = dict(tulos="EI TIETOA", syy=str(e))
        print(json.dumps(dict(kohde=l, **r), ensure_ascii=False))
