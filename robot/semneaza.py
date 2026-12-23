"""Verifică și semnează lista de noutăți legislative pentru ContaDesk.

Folosire:
  python semneaza.py noutati.json noutati.semnat.json [cheie_privata_noutati.pem]
Cheia se poate da și prin variabila de mediu NOUTATI_CHEIE (textul PEM), cum se face pe GitHub.
Cheia de semnare a noutăților este separată de cheia licențelor.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

MODULE = {"profit", "micro", "tva", "salarii", "declaratii", "contabilitate", "alte"}
IMPORTANTA = {"critic", "important", "info"}
PAGINI = {"acasa", "facturi", "plati", "calcul_salarii", "verificare_salarii", "impozit", "rapoarte"}
OBLIGATORII = ("id", "titlu", "rezumat", "act", "module", "importanta")


def valideaza(d: dict) -> list[str]:
    erori = []
    if d.get("format") != 1:
        erori.append("format trebuie să fie 1")
    if not isinstance(d.get("revizie"), int) or d["revizie"] < 1:
        erori.append("revizie trebuie să fie un număr întreg pozitiv, mărit la fiecare publicare")
    try:
        date.fromisoformat(d.get("actualizat", ""))
    except (TypeError, ValueError):
        erori.append("actualizat trebuie să fie o dată AAAA-LL-ZZ")
    ids = set()
    for i, n in enumerate(d.get("noutati", []), 1):
        et = f"noutatea {i} ({n.get('id', '?')})"
        for c in OBLIGATORII:
            if not n.get(c):
                erori.append(f"{et}: lipsește „{c}”")
        if n.get("id") in ids:
            erori.append(f"{et}: id repetat")
        ids.add(n.get("id"))
        if not re.fullmatch(r"[a-z0-9-]{4,80}", str(n.get("id", ""))):
            erori.append(f"{et}: id doar cu litere mici, cifre și cratimă")
        for c in ("publicat", "in_vigoare", "termen"):
            if n.get(c):
                try:
                    date.fromisoformat(n[c])
                except ValueError:
                    erori.append(f"{et}: {c} nu este o dată AAAA-LL-ZZ")
        if set(n.get("module", [])) - MODULE:
            erori.append(f"{et}: module necunoscute {sorted(set(n['module']) - MODULE)}")
        if n.get("importanta") not in IMPORTANTA:
            erori.append(f"{et}: importanta trebuie să fie critic, important sau info")
        if set(n.get("pagini", [])) - PAGINI:
            erori.append(f"{et}: pagini necunoscute {sorted(set(n['pagini']) - PAGINI)}")
        if n.get("sursa") and not str(n["sursa"]).startswith("https://"):
            erori.append(f"{et}: sursa trebuie să înceapă cu https://")
    return erori


def semneaza(continut: str, pem: bytes) -> dict:
    from cryptography.hazmat.primitives import serialization
    cheie = serialization.load_pem_private_key(pem, None)
    sem = cheie.sign(continut.encode("utf-8"))
    return {"continut": continut, "semnatura": base64.b64encode(sem).decode()}


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    sursa, dest = Path(argv[1]), Path(argv[2])
    text = sursa.read_text(encoding="utf-8")
    d = json.loads(text)
    erori = valideaza(d)
    if erori:
        print("Lista NU a fost semnată:\n - " + "\n - ".join(erori))
        return 1
    pem = Path(argv[3]).read_bytes() if len(argv) > 3 else os.environ.get("NOUTATI_CHEIE", "").encode()
    if not pem.strip():
        print("Lipsește cheia de semnare (argument sau NOUTATI_CHEIE).")
        return 1
    continut = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    dest.write_text(json.dumps(semneaza(continut, pem), ensure_ascii=False), encoding="utf-8")
    print(f"Semnat: {dest} (revizia {d['revizie']}, {len(d.get('noutati', []))} noutăți)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
