"""Robotul „Legislație la zi”: caută zilnic actele normative noi pe Portalul legislativ
(legislatie.just.ro, Ministerul Justiției) și le păstrează pe cele care pot privi munca din ContaDesk.

Actele noi primesc numerele cele mai mari de pe portal, așa că robotul citește paginile publice
/Public/DetaliiDocument/{id} de la ultimul număr văzut în sus, cu cel mult o cerere pe secundă,
și se oprește după o serie lungă de numere fără act. Nu publică nimic: scrie lista de acte găsite
(candidati.md), din care un om alege ce intră în noutati.json.

Folosire:  python robot/cauta_acte.py   (scrie robot/stare.json și candidati.md)
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://legislatie.just.ro/Public/DetaliiDocument/{}"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36 ContaDesk-noutati")
PAUZA = 1.1                  # secunde între cereri (portalul limitează cererile repetate)
SERIE_GOALA = 80             # numere consecutive fără act => am trecut de cel mai nou act
MAX_CERERI = int(os.environ.get("MAX_CERERI", "2500"))
PRIVIRE_INAPOI = 400         # la prima rulare: câte numere sub cel mai nou act se verifică
RADACINA = Path(__file__).resolve().parents[1]
STARE = RADACINA / "robot" / "stare.json"
IESIRE = RADACINA / "candidati.md"

# Cuvinte din titlu (fără diacritice, litere mici) care fac un act relevant pentru ContaDesk.
TITLU = [
    "codul fiscal", "227/2015", "codul de procedura fiscala", "207/2015", "salariul de baza minim",
    "salariului de baza minim", "impozit", "taxei pe valoarea adaugata", "taxa pe valoarea adaugata", " tva",
    "contributi", "microintreprinder", "declaratie", "declaratiei", "declaratiilor", "formular", "e-factura",
    "saf-t", "contabilitat", "82/1991", "1802/2014", "situatiilor financiare", "fiscal", "dividend",
    "casa de marcat", "aparatelor de marcat", "tichete de masa", "concedii medicale", "asigurarilor sociale",
    "codul muncii", "53/2003", "evidenta fiscala",
]
# Emitenți ale căror acte sunt aproape întotdeauna relevante.
EMITENTI = ["agentia nationala de administrare fiscala", "ministerul finantelor"]


def fara_diacritice(t: str) -> str:
    t = t.replace("ş", "ș").replace("ţ", "ț").replace("Ş", "Ș").replace("Ţ", "Ț")
    t = unicodedata.normalize("NFKD", t)
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def _curat(fragment: str) -> str:
    fragment = re.sub(r"<(script|style).*?</\1>", " ", fragment, flags=re.S | re.I)
    fragment = re.sub(r"<br\s*/?>", " ", fragment, flags=re.I)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(fragment).replace("\xa0", " ")).strip()


def _span(pagina: str, clasa: str) -> str:
    m = re.search(rf'<span class="{clasa}"[^>]*>(.*?)</span>', pagina, re.S)
    return _curat(m.group(1)) if m else ""


def citeste_act(id_act: int, pagina: str) -> dict | None:
    """Datele de identificare ale unui act din pagina portalului; None dacă pagina nu conține un act."""
    if 'class="S_DEN"' not in pagina:
        return None
    den, par = _span(pagina, "S_DEN"), _span(pagina, "S_PAR")
    return {"id": id_act, "titlu": f"{den} {par}".strip(), "denumire": den,
            "emitent": _span(pagina, "S_EMT_BDY"), "publicatie": _span(pagina, "S_PUB_BDY"),
            "link": BASE.format(id_act)}


def relevant(act: dict) -> list[str]:
    """Motivele pentru care actul pare relevant (lista goală = nu e relevant)."""
    t = fara_diacritice(" " + act["titlu"])
    e = fara_diacritice(act["emitent"])
    motive = [c.strip() for c in TITLU if c in t]
    motive += [f"emitent: {x}" for x in EMITENTI if x in e]
    return motive


_ultima = [0.0]


def descarca(id_act: int) -> str | None:
    """Pagina actului; None pentru un număr fără act; ridică excepție la erori temporare."""
    asteapta = PAUZA - (time.time() - _ultima[0])
    if asteapta > 0:
        time.sleep(asteapta)
    req = urllib.request.Request(BASE.format(id_act), headers={"User-Agent": UA})
    for incercare in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                _ultima[0] = time.time()
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            _ultima[0] = time.time()
            if e.code in (404, 500):
                return None
            if e.code in (429, 503):
                time.sleep(10 * (incercare + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (incercare + 1))
    raise RuntimeError(f"portalul nu răspunde pentru numărul {id_act}")


class Contor:
    def __init__(self):
        self.n = 0

    def pagina(self, id_act: int) -> str | None:
        if self.n >= MAX_CERERI:
            raise StopIteration
        self.n += 1
        return descarca(id_act)


def _viu_langa(c: Contor, x: int, fereastra: int = 40) -> bool:
    for i in range(x, x + fereastra):
        p = c.pagina(i)
        if p and 'class="S_DEN"' in p:
            return True
    return False


def gaseste_varful(c: Contor, jos: int = 250_000, sus: int = 3_000_000) -> int:
    """Cel mai mare număr de act aproximativ (căutare binară pe ferestre de 40 de numere)."""
    if not _viu_langa(c, jos):
        raise RuntimeError("nu găsesc acte la numărul de pornire; verifică portalul")
    while sus - jos > 40:
        mij = (jos + sus) // 2
        if _viu_langa(c, mij):
            jos = mij
        else:
            sus = mij
    return jos


def ruleaza() -> int:
    stare = json.loads(STARE.read_text(encoding="utf-8")) if STARE.exists() else {}
    c = Contor()
    candidati, ultimul_viu = [], stare.get("ultimul_id")
    try:
        if not ultimul_viu:
            varf = gaseste_varful(c)
            ultimul_viu = varf - PRIVIRE_INAPOI
            print(f"Prima rulare: cel mai nou act este în jurul numărului {varf}; verific de la {ultimul_viu}.")
        id_act, goale = int(ultimul_viu) + 1, 0
        while goale < SERIE_GOALA:
            pagina = c.pagina(id_act)
            act = citeste_act(id_act, pagina) if pagina else None
            if act:
                goale, ultimul_viu = 0, id_act
                motive = relevant(act)
                if motive:
                    act["motive"] = motive
                    candidati.append(act)
            else:
                goale += 1
            id_act += 1
    except StopIteration:
        print(f"Am atins limita de {MAX_CERERI} cereri; continui la următoarea rulare.")
    stare.update(ultimul_id=ultimul_viu, verificat=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 cereri=c.n)
    STARE.write_text(json.dumps(stare, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    scrie_candidati(candidati)
    print(f"Cereri: {c.n}. Acte relevante găsite: {len(candidati)}. Ultimul număr cu act: {ultimul_viu}.")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"gasite={len(candidati)}\n")
    return 0


def scrie_candidati(candidati: list[dict]) -> None:
    if not candidati:
        IESIRE.write_text("", encoding="utf-8")
        return
    r = ["Robotul a găsit acte noi publicate pe Portalul legislativ care pot privi ContaDesk.",
         "Pentru fiecare act relevant se adaugă o intrare în `noutati.json` (titlu, rezumat, ce face ContaDesk, "
         "Monitorul Oficial, data intrării în vigoare); actele fără legătură se ignoră. După verificare, "
         "închide acest mesaj.", ""]
    for a in candidati:
        r.append(f"- [ ] **{a['titlu']}**")
        r.append(f"  - {a['emitent'] or 'emitent necunoscut'} · {a['publicatie'] or 'publicație necunoscută'}")
        r.append(f"  - {a['link']} · de ce: {', '.join(a['motive'][:4])}")
    IESIRE.write_text("\n".join(r) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(ruleaza())
