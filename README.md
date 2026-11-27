# MyIPTV TV programa (EPG)

> Išsami instrukcija – MyIPTV repozitorijoje: `docs/TV-PROGRAMA.md`.

Kasdien automatiškai surenkama TV programa MyIPTV kanalams.

**Nuoroda MyIPTV programėlei** (Nustatymai → TV programa → Bendri TV programos šaltiniai):

```
https://github.com/algisp911-debug/myiptv-epg/releases/latest/download/epg.xml.gz
```

- `channels.txt` – kanalų pavadinimai ir tvg-id (be nuorodų ir slaptažodžių).
- `sources.txt` – iš kur imama programa (pirmasis svarbiausias).
- Paskutinio surinkimo ataskaita – Releases → latest.
- Paleisti rankiniu būdu: Actions → „TV programa (EPG)“ → Run workflow.

## Kai tiekėjai prideda naujų kanalų
MyIPTV administravimo puslapis → „TV programos šaltiniai“ → **„⬇ Atsisiųsti kanalų sąrašą (channels.txt)“** →
čia „Add file“ → „Upload files“ → įkelkite `channels.txt` → „Commit changes“. Kitą naktį programa bus ieškoma ir naujiems kanalams
(arba Actions → „TV programa (EPG)“ → Run workflow – iškart).
