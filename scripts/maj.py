#!/usr/bin/env python3
"""Met à jour site/records.json à partir des rankings publics de la FFN (extranat).

Le fichier garde, pour chaque sexe, bassin et épreuve, le meilleur temps réalisé à chaque
âge (10 à 18 ans) et toutes catégories ("TC"). La règle « un record établi plus jeune
compte aussi pour les âges suivants » est appliquée par la page, pas ici.
"""
import datetime as dt
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

CLUB = "958"  # AVAN Villeneuve-d'Ascq
URL = "https://ffn.extranat.fr/webffn/nat_rankings.php"
FICHIER = Path(__file__).resolve().parent.parent / "site" / "records.json"
AGES = range(10, 19)
VIDE = "Les rankings n'existent pas"


class Lignes(HTMLParser):
    """Découpe la page en lignes de tableau : texte de chaque cellule td."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lignes, self.cellules, self.tampon, self.texte = [], [], None, []

    def _fin_cellule(self):
        if self.tampon is not None:
            self.cellules.append(" ".join("".join(self.tampon).split()))
            self.tampon = None

    def _fin_ligne(self):
        self._fin_cellule()
        texte = " ".join("".join(self.texte).split())
        if texte:
            self.lignes.append((texte, self.cellules))
        self.cellules, self.texte = [], []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._fin_ligne()
        elif tag in ("td", "th"):
            self._fin_cellule()
            if tag == "td":
                self.tampon = []

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self._fin_cellule()
        elif tag in ("tr", "table"):
            self._fin_ligne()

    def handle_data(self, data):
        self.texte.append(data)
        if self.tampon is not None:
            self.tampon.append(data)


def centiemes(texte):
    m = re.fullmatch(r"(?:(\d+):)?(?:(\d+):)?(\d+)[.,](\d\d)", texte.strip())
    if not m:
        return None
    a, b, s, c = m.groups()
    minutes = int(a) * 60 + int(b) if a and b else int(a or 0)
    return (minutes * 60 + int(s)) * 100 + int(c)


def lire_page(html, sexe, bassin):
    """Performances de la page. Lève une erreur si elle ne correspond pas à la demande."""
    p = Lignes()
    p.feed(html)
    p.close()
    p._fin_ligne()
    perfs, epreuve = [], None
    for texte, cellules in p.lignes:
        titre = re.match(r"(\d+) (Nage Libre|Dos|Brasse|Papillon|4 Nages) (Dames|Messieurs)\b(.*)", texte, re.I)
        if titre:
            dist, nage, genre, reste = titre.groups()
            if (genre.lower() == "messieurs") != (sexe == 1):
                raise ValueError(f"page inattendue : {texte[:80]!r}")
            b = re.search(r"Bassin\s*:\s*(\d+)", reste)
            if b and int(b[1]) != bassin:
                raise ValueError(f"bassin inattendu : {texte[:80]!r}")
            epreuve = f"{dist} {nage.title()}"
            continue
        if epreuve is None or len(cellules) < 5:
            continue
        qui = re.match(r"(.*?)\s*\((\d{4})/\d+ ans\)", cellules[1])
        temps = centiemes(cellules[2])
        date = re.search(r"(\d\d)/(\d\d)/(\d{4})", cellules[4])
        if qui and temps and date:
            j, m, a = date.groups()
            perfs.append({"s": sexe, "b": bassin, "e": epreuve, "n": qui[1],
                          "a": int(qui[2]), "t": temps, "d": f"{a}-{m}-{j}"})
    return perfs


def telecharger(saison, bassin, sexe):
    q = urllib.parse.urlencode({"idact": "nat", "idopt": "sai", "go": "clb", "idsai": saison,
                                "idbas": bassin, "idsex": sexe, "idclb": CLUB})
    req = urllib.request.Request(f"{URL}?{q}", headers={"User-Agent": "Mozilla/5.0 (records-club; 1 passage par semaine)"})
    for essai in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                brut = r.read()
                return brut.decode(r.headers.get_content_charset() or "utf-8", "replace")
        except OSError as e:
            if essai == 2:
                raise
            print(f"  nouvel essai ({e})", file=sys.stderr)
            time.sleep(15 * (essai + 1))


def fusionner(records, perfs, jour):
    """Ajoute les perfs meilleures que les records connus. Rend la liste des changements."""
    index = {(r["s"], r["b"], r["e"], r["c"]): r for r in records}
    avant = dict(index)
    for p in sorted(perfs, key=lambda p: (p["t"], p["d"])):
        age = int(p["d"][:4]) - p["a"]
        for c in ([str(age)] if age in AGES else []) + ["TC"]:
            cle = (p["s"], p["b"], p["e"], c)
            if cle not in index or p["t"] < index[cle]["t"]:
                index[cle] = {**p, "c": c, "vu": jour}
    changes = []
    for cle, r in index.items():
        if r is avant.get(cle):
            continue
        # Un temps battu par un nageur plus jeune n'est pas un vrai record de l'âge
        if r["c"] != "TC" and any(
                (o := index.get((*cle[:3], str(a)))) and o["t"] <= r["t"] for a in range(10, int(r["c"]))):
            continue
        anciens = [avant[k] for a in ([r["c"]] if r["c"] == "TC" else [str(x) for x in range(10, int(r["c"]) + 1)])
                   if (k := (*cle[:3], a)) in avant]
        vieux = min(anciens, key=lambda o: o["t"], default=None)
        changes.append({**r, "avant": {k: vieux[k] for k in ("n", "t", "d")} if vieux else None})
    return list(index.values()), changes


def main():
    aujourdhui = dt.date.today()
    donnees = json.loads(FICHIER.read_text("utf-8"))
    perfs = []
    for saison in (aujourdhui.year - 1, aujourdhui.year):
        for bassin in (25, 50):
            for sexe in (1, 2):
                html = telecharger(saison, bassin, sexe)
                lues = lire_page(html, sexe, bassin)
                print(f"saison {saison}, {bassin} m, {'hommes' if sexe == 1 else 'femmes'} : {len(lues)} performances")
                # En début d'année la nouvelle saison est vide ; la précédente ne l'est jamais
                if not lues and (saison < aujourdhui.year or VIDE not in html.replace("&#039;", "'").replace("’", "'")):
                    raise SystemExit("Page FFN illisible : rien n'est modifié.")
                perfs += lues
                time.sleep(3)
    donnees["records"], changes = fusionner(donnees["records"], perfs, aujourdhui.isoformat())
    donnees["records"].sort(key=lambda r: (r["s"], r["b"], r["e"], r["c"]))
    donnees["nouveaux"] = (sorted(changes, key=lambda r: r["d"], reverse=True) + donnees["nouveaux"])[:60]
    donnees["verifie"] = aujourdhui.isoformat()
    FICHIER.write_text(json.dumps(donnees, ensure_ascii=False, indent=0) + "\n", "utf-8")
    print(f"{len(changes)} record(s) amélioré(s)")
    for c in changes:
        print(f"  {'H' if c['s'] == 1 else 'F'} {c['b']} m {c['e']} {c['c']} : {c['t'] / 100:.2f} s, {c['n']}, {c['d']}")


if __name__ == "__main__":
    main()
