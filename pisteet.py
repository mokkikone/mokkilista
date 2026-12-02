# Mökin pisteet samalla kaavalla kuin luokittelutaulukon (Mökkien luokittelu koko alue) Pisteet-sarake.
# Painot, rajat ja luokkien pisteet ovat tiedostossa kriteerit.json, joka vastaa taulukon Kriteerit-välilehteä.
# Jos Kriteerit-välilehteä muutetaan, sama muutos pitää tehdä kriteerit.json-tiedostoon.
# Kohteen kentät: vesi ("meri" tai järven nimi), ha (järven koko), tontti (m²), rantaviiva (m),
# suunta (etelä, kaakko, ...), sauna (olemassa tai rakennettavissa) ja kunto (hyvä, tyydyttävä tai välttävä).
# Puuttuva tai tuntematon tieto saa puuttuvan tiedon pisteet.
import json, math, os

KRITEERIT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kriteerit.json"), encoding="utf-8"))


def _liukuva(arvo, k, puuttuva):
    if arvo is None:
        return puuttuva
    if arvo < k["alaraja"]:
        return 0
    erotus = arvo - k["alaraja"]
    if k["askel"] > 0:
        erotus = math.floor(erotus / k["askel"]) * k["askel"]  # Excelin FLOOR
    return min(10, k["pisteet_alarajalla"] + (10 - k["pisteet_alarajalla"]) * erotus / (k["ylaraja"] - k["alaraja"]))


def _luokka(arvo, taulukko, puuttuva):
    if not arvo:
        return puuttuva
    return taulukko.get(str(arvo).strip().lower(), puuttuva)


def osapisteet(k):
    K, p = KRITEERIT, KRITEERIT["puuttuva"]
    return {
        "jarvi": 10 if k.get("vesi") == "meri" else _liukuva(k.get("ha"), K["jarvi"], p),
        "tontti": _liukuva(k.get("tontti"), K["tontti"], p),
        "rantaviiva": _liukuva(k.get("rantaviiva"), K["rantaviiva"], p),
        "suunta": _luokka(k.get("suunta"), K["suunta"], p),
        "sauna": _luokka(k.get("sauna"), K["sauna"], p),
        "kunto": _luokka(k.get("kunto"), K["kunto"], p),
    }


def pisteet(k):
    """Painotetut pisteet 0–10, tarkka arvo."""
    o = osapisteet(k)
    return sum(o[n] * KRITEERIT["painot"][n] for n in o) / 100


if __name__ == "__main__":
    import sys
    for k in json.load(open(sys.argv[1], encoding="utf-8")):
        print(k.get("osoite"), round(pisteet(k), 2))
