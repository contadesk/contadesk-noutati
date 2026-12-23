# ContaDesk – Legislație la zi

Lista modificărilor legislative afișată în ContaDesk, în pagina „Legislație la zi”, pe pagina Acasă și pe paginile de calcul afectate.

## Ce se află aici

| Fișier | Rol |
|---|---|
| `noutati.json` | Lista propriu-zisă, editată de om. |
| `noutati.semnat.json` | Lista semnată digital, citită de programe. Se generează automat; nu se editează. |
| `robot/cauta_acte.py` | Robotul care caută zilnic acte noi pe Portalul legislativ (legislatie.just.ro). |
| `robot/semneaza.py` | Verifică lista și o semnează. |
| `robot/stare.json` | Ultimul act verificat de robot. |
| `.github/workflows/` | Rulările automate: căutarea zilnică și publicarea listei. |

Aici nu se pun niciodată codul programului, cheile private sau date despre clienți.

## Cum funcționează

1. **În fiecare dimineață**, robotul verifică actele noi publicate pe Portalul legislativ al Ministerului Justiției. Dacă găsește acte care pot privi ContaDesk (Codul fiscal, Codul de procedură fiscală, ordine ANAF și ale Ministerului Finanțelor, salariul minim, contabilitate), deschide un mesaj în fila **Issues**, cu titlul „Acte noi de verificat”. GitHub trimite și un e-mail.
2. **Un om verifică** actele și adaugă în `noutati.json` doar modificările relevante, cu explicația pentru utilizatori.
3. **La salvarea** fișierului `noutati.json`, lista este verificată și semnată automat. Programele ContaDesk o preiau în câteva ore.

Dacă `noutati.json` are o greșeală (o dată scrisă greșit, un câmp lipsă), lista **nu** se publică. Programele păstrează lista anterioară, iar rularea apare cu roșu în fila **Actions**, cu explicația greșelii.

## O intrare din listă

```json
{
  "id": "2027-exemplu-modificare",
  "titlu": "Titlul scurt al modificării",
  "rezumat": "Ce se schimbă, în 2–3 propoziții.",
  "contadesk": "Ce face ContaDesk (calcul actualizat sau ce trebuie verificat manual).",
  "act": "OUG nr. 1/2027",
  "monitor": "Monitorul Oficial, Partea I, nr. 1 din 5 ianuarie 2027",
  "sursa": "https://legislatie.just.ro/Public/DetaliiDocument/...",
  "publicat": "2027-01-05",
  "in_vigoare": "2027-01-08",
  "termen": null,
  "module": ["profit"],
  "importanta": "important",
  "pagini": ["impozit"]
}
```

- `module`: profit, micro, tva, salarii, declaratii, contabilitate, alte.
- `importanta`: **critic** (schimbă un calcul sau un termen), **important** sau **info**.
- `pagini`: paginile pe care apare banda galbenă de atenție: impozit, calcul_salarii, verificare_salarii, facturi, plati, rapoarte. Se completează doar pentru modificările care schimbă munca de pe acea pagină.
- La fiecare publicare se mărește cu 1 numărul `revizie` din capul fișierului și se schimbă data `actualizat`.

## Configurare (o singură dată)

1. **Secretul de semnare:** Settings → Secrets and variables → Actions → New repository secret. La „Name” scrie `NOUTATI_CHEIE`. La „Secret” lipește tot conținutul fișierului `cheie_privata_noutati.pem`: deschide-l cu Notepad, apasă Ctrl+A, apoi Ctrl+C. Cheia este diferită de cea a licențelor și nu se pune niciodată în fișierele din depozit.
2. **Permisiuni:** Settings → Actions → General → Workflow permissions: alege „Read and write permissions”, apoi apasă „Save”.
3. **Prima rulare:** fila Actions → „Caută acte noi” → „Run workflow”. Prima rulare durează în jur de 15 minute, pentru că robotul caută întâi cel mai nou act de pe portal. Următoarele durează câteva minute.
