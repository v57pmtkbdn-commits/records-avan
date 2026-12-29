import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import maj

PAGE = """<table><tr><th colspan=9>50 Nage Libre Messieurs - Saison : 2026 - Bassin : 25m</th></tr>
<tr><td>1.</td><td><a href="?idrch_id=1">DUPONT Léo (2012/14 ans) FRA</a></td>
<td><button data-tippy-content="&lt;p&gt;25m 00:12.00&lt;/p&gt;">00:25.50</button></td><td>LILLE (FRA)</td><td>07/12/2026</td><td>900 pts</td></tr>
<tr><td>2.</td><td><a href="?idrch_id=2">MARTIN Paul (2011/15 ans) FRA</a></td>
<td>00:25.60</td><td>LILLE (FRA)</td><td>07/12/2026</td><td>890 pts</td></tr></table>"""


class T(unittest.TestCase):
    def test_temps(self):
        self.assertEqual(maj.centiemes("00:25.50"), 2550)
        self.assertEqual(maj.centiemes("18:05.20"), 108520)
        self.assertIsNone(maj.centiemes("NC"))

    def test_page(self):
        p = maj.lire_page(PAGE, 1, 25)
        self.assertEqual([(x["n"], x["t"], x["d"], x["e"]) for x in p],
                         [("DUPONT Léo", 2550, "2026-12-07", "50 Nage Libre"), ("MARTIN Paul", 2560, "2026-12-07", "50 Nage Libre")])
        with self.assertRaises(ValueError):
            maj.lire_page(PAGE, 2, 25)
        with self.assertRaises(ValueError):
            maj.lire_page(PAGE, 1, 50)

    def test_fusion(self):
        base = {"s": 1, "b": 25, "e": "50 Nage Libre", "d": "2020-01-01", "a": 2006}
        recs = [{**base, "c": "14", "t": 2600, "n": "A"}, {**base, "c": "15", "t": 2590, "n": "B"}, {**base, "c": "TC", "t": 2300, "n": "C"}]
        out, ch = maj.fusionner(recs, maj.lire_page(PAGE, 1, 25), "2026-12-29")
        d = {r["c"]: r for r in out}
        self.assertEqual((d["14"]["t"], d["15"]["t"], d["TC"]["t"]), (2550, 2560, 2300))
        # le 15 ans (25.60) reste derrière le nouveau 14 ans (25.50) : pas annoncé
        self.assertEqual([(c["c"], c["avant"]["n"]) for c in ch], [("14", "A")])
        self.assertEqual(maj.fusionner(out, maj.lire_page(PAGE, 1, 25), "2027-01-04")[1], [])


unittest.main()
