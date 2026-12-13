"""Datum-Test (Korrektur Datum): „Datum & Zeit“ im Fenster „Spiel bearbeiten“ – mit fester Uhrzeit.

Prüft:
- sichtbar: Tag (Kalender) und zwei Auswahlfelder Stunde (00–23) und Minute (00/15/30/45); kein datetime-local mehr
  (ein Tipp auf die Zeit öffnet keinen Kalender); gespeichert wird über das versteckte Feld spiel_datum
- neues Spiel und „Spiel zurücksetzen“ (echte Klicks): heute, aktuelle Stunde, Minute auf die Viertelstunde abgerundet,
  aus der Ortszeit (Zeitzone Europe/Zurich; kurz nach Mitternacht ist UTC noch am Vortag)
- Startwerte erst mit „Fertig“ gespeichert: „Abbrechen“/Esc und ein späteres Speichern übernehmen nichts
- gespeichertes Spiel behält Datum und Zeit Zeichen für Zeichen („Fertig“ ohne Änderung, Abbrechen)
- gespeichertes Spiel ohne Datum bleibt leer („––“); Tag wählen setzt die Zeit von jetzt
- alte Zeit 17:20: Minute 20 erscheint in der Auswahl, bleibt beim Speichern (auch wenn nur der Tag geändert wird)
- Speicherformat genau „JJJJ-MM-TTTHH:MM“ bzw. „“; Sprung „Datum fehlt“ landet auf dem Tag
- Grössen 834 × 1194 und 1194 × 834 (iPad), 1440 × 900 (Mac): Ziele mind. 44 px, nichts abgeschnitten; DE/EN
Aufruf: python3 tests/tools/datum-test.py   (Abbruchcode 1 bei Fehlern)
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from werkzeug import REPO, Browser, server, daten_setzen, LEER, fuehre_aus, pruefliste  # noqa: E402

GESPEICHERT = "JSON.parse(localStorage.getItem('referee_multi_supervision_data') || 'null')"
OFFEN = "document.getElementById('spielDialog').open"
FELDER = """(() => { const w = (id) => document.getElementById(id).value;
  return { tag: w('spiel_tag'), stunde: w('spiel_stunde'), minute: w('spiel_minute'),
    minuten: [...document.getElementById('spiel_minute').options].map((o) => o.value),
    stunden: [...document.getElementById('spiel_stunde').options].map((o) => o.value) }; })()"""
FORMAT = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$')
STUNDEN = [f'{i:02d}' for i in range(24)]


def feste_uhr(jahr, monat, tag, stunde, minute):
    """Date mit fester Ortszeit (Monat ab 1), vor allen Skripten der Seite."""
    return ("(() => { const T = new Date(%d, %d, %d, %d, %d, 0).getTime(); const D = Date;"
            " class F extends D { constructor(...a) { super(...(a.length ? a : [T])); } static now() { return T; } }"
            " window.Date = F; })()" % (jahr, monat - 1, tag, stunde, minute))


def main():
    fehler = pruefliste()

    def pruefe(ok, text):
        if not ok:
            fehler.append(text)

    srv = server(REPO, {'/__leer': LEER})
    try:
        with Browser() as b:
            b.befehl('Emulation.setTimezoneOverride', timezoneId='Europe/Zurich')
            uhr = [None]

            def stelle_uhr(*zeit):
                if uhr[0]:
                    b.vor_laden_weg(uhr[0])
                uhr[0] = b.vor_laden(feste_uhr(*zeit))

            def start(spiel=True, sprache='de', w=1194, h=834, aendern=None):
                b.fenster(w, h)
                daten_setzen(b, srv.basis, spiel=spiel, sprache=sprache)
                if aendern:
                    b.js("(() => { const d = %s; %s localStorage.setItem('referee_multi_supervision_data', JSON.stringify(d)); })()"
                         % (GESPEICHERT, aendern))
                b.oeffnen(srv.basis + '/index.html')

            def setze(id_, wert):
                b.js(f"(() => {{ const e = document.getElementById({id_!r}); e.value = {wert!r}; e.dispatchEvent(new Event('input', {{ bubbles: true }})); e.dispatchEvent(new Event('change', {{ bubbles: true }})); }})()")

            def gespeichert_datum():
                d = b.js(GESPEICHERT)
                return ((d or {}).get('global') or {}).get('spiel_datum', '<fehlt>')

            # 1. Aufbau: Tag als Kalender, Stunde und Minute als Auswahl; kein datetime-local
            stelle_uhr(2026, 12, 13, 19, 52)
            start()
            arten = b.js("({ tag: document.getElementById('spiel_tag').type, stunde: document.getElementById('spiel_stunde').tagName,"
                         " minute: document.getElementById('spiel_minute').tagName, versteckt: document.getElementById('spiel_datum').type,"
                         " alt: document.querySelectorAll('#spielDialog input[type=\"datetime-local\"]').length })")
            pruefe(arten == {'tag': 'date', 'stunde': 'SELECT', 'minute': 'SELECT', 'versteckt': 'hidden', 'alt': 0},
                   f'Aufbau Datum & Zeit: {arten}')

            # 2. Neues Spiel: heute, 19 Uhr, 45 (19:52 abgerundet); gespeichert erst mit „Fertig“
            start(spiel=False)
            pruefe(b.js(OFFEN), 'Neues Spiel: Fenster nicht offen')
            f = b.js(FELDER)
            pruefe((f['tag'], f['stunde'], f['minute']) == ('2026-12-13', '19', '45'), f'Neues Spiel 19:52: Startwerte {f}')
            pruefe(f['stunden'] == STUNDEN, f'Stunden-Auswahl: {f["stunden"]}')
            pruefe(f['minuten'] == ['00', '15', '30', '45'], f'Minuten-Auswahl: {f["minuten"]}')
            pruefe(gespeichert_datum() in ('', '<fehlt>'), f'Neues Spiel: Startwerte vor „Fertig“ gespeichert ({gespeichert_datum()!r})')
            b.taste('Escape')
            b.js('saveGlobalState()')   # z. B. Gespann-Notiz: darf die verworfenen Startwerte nicht mitnehmen
            pruefe(gespeichert_datum() in ('', '<fehlt>'), f'Neues Spiel: nach Abbrechen Datum gespeichert ({gespeichert_datum()!r})')
            b.klick('#spielTitel')
            f = b.js(FELDER)
            pruefe((f['tag'], f['stunde'], f['minute']) == ('2026-12-13', '19', '45'), f'Neues Spiel, wieder geöffnet: {f}')
            setze('spiel_gegner', 'Gastteam')
            b.klick('#sfFertig')
            pruefe(gespeichert_datum() == '2026-12-13T19:45', f'Neues Spiel: gespeichert {gespeichert_datum()!r}, erwartet 2026-12-13T19:45')
            ref = b.js(GESPEICHERT)['referees']
            visum = [r.get('visum_ort_datum') for r in ref.values() if r.get('visum_ort_datum')]
            pruefe(visum and all('13.12.2026' in v for v in visum), f'Neues Spiel: Visum {visum}')

            # 3. Kurz nach Mitternacht: Ortszeit (UTC wäre noch am Vortag, 23 Uhr)
            stelle_uhr(2026, 12, 14, 0, 7)
            start(spiel=False)
            f = b.js(FELDER)
            pruefe((f['tag'], f['stunde'], f['minute']) == ('2026-12-14', '00', '00'), f'Neues Spiel 00:07 Ortszeit: Startwerte {f}')
            b.klick('#sfFertig')
            pruefe(gespeichert_datum() == '2026-12-14T00:00', f'Neues Spiel 00:07: gespeichert {gespeichert_datum()!r}')
            # volle Viertelstunde bleibt (10:30 -> 30)
            stelle_uhr(2026, 12, 13, 10, 30)
            start(spiel=False)
            f = b.js(FELDER)
            pruefe((f['stunde'], f['minute']) == ('10', '30'), f'Neues Spiel 10:30: Startwerte {f}')

            # 4. „Spiel zurücksetzen“ (echte Klicks): wieder Startwerte von jetzt
            stelle_uhr(2026, 12, 13, 19, 52)
            start(aendern="d.global.spiel_datum = '2026-11-07T17:30';")
            b.klick('#btnMehr'); b.klick('#menuReset'); b.klick('.fenster-knopf-gefahr')
            b.js('new Promise((r) => setTimeout(r, 800))')
            pruefe(b.js(OFFEN), 'Nach „Spiel zurücksetzen“: Fenster nicht offen')
            f = b.js(FELDER)
            pruefe((f['tag'], f['stunde'], f['minute']) == ('2026-12-13', '19', '45'), f'Nach „Spiel zurücksetzen“: {f}')

            # 5. Gespeichertes Spiel behält Datum und Zeit, Zeichen für Zeichen
            start(aendern="d.global.spiel_datum = '2026-11-07T17:30';")
            b.klick('#spielTitel')
            f = b.js(FELDER)
            pruefe((f['tag'], f['stunde'], f['minute']) == ('2026-11-07', '17', '30'), f'Gespeichertes Spiel zeigt {f}')
            b.klick('#sfFertig')
            pruefe(gespeichert_datum() == '2026-11-07T17:30', f'Gespeichertes Spiel: nach „Fertig“ {gespeichert_datum()!r}')
            b.klick('#spielTitel'); setze('spiel_stunde', '09'); b.taste('Escape')
            pruefe(gespeichert_datum() == '2026-11-07T17:30', f'Gespeichertes Spiel: Abbrechen speichert {gespeichert_datum()!r}')
            b.klick('#spielTitel'); setze('spiel_stunde', '09'); setze('spiel_minute', '00'); b.klick('#sfFertig')
            pruefe(gespeichert_datum() == '2026-11-07T09:00', f'Stunde 09 / Minute 00: gespeichert {gespeichert_datum()!r}')
            # Beispielspiel unverändert (Wert aus der Beispieldatei, ohne Eingriff)
            start()
            vorher = gespeichert_datum()
            b.klick('#spielTitel'); b.klick('#sfFertig')
            pruefe(gespeichert_datum() == vorher, f'Beispielspiel: {vorher!r} wurde zu {gespeichert_datum()!r}')

            # 6. Alte Zeit 17:20 (keine Viertelstunde): angezeigt und unverändert gespeichert
            start(aendern="d.global.spiel_datum = '2026-11-07T17:20';")
            b.klick('#spielTitel')
            f = b.js(FELDER)
            pruefe((f['tag'], f['stunde'], f['minute']) == ('2026-11-07', '17', '20'), f'Alte Zeit 17:20 angezeigt als {f}')
            pruefe(f['minuten'] == ['00', '15', '20', '30', '45'], f'Alte Zeit 17:20: Minuten-Auswahl {f["minuten"]}')
            b.klick('#sfFertig')
            pruefe(gespeichert_datum() == '2026-11-07T17:20', f'Alte Zeit 17:20: nach „Fertig“ {gespeichert_datum()!r}')
            b.klick('#spielTitel'); setze('spiel_tag', '2026-11-08'); b.klick('#sfFertig')
            pruefe(gespeichert_datum() == '2026-11-08T17:20', f'Alte Zeit 17:20, nur Tag geändert: {gespeichert_datum()!r}')
            b.oeffnen(srv.basis + '/index.html')
            b.klick('#spielTitel')
            pruefe(b.js(FELDER)['minute'] == '20', f'Alte Zeit 17:20 nach Neuladen: {b.js(FELDER)}')
            b.taste('Escape')

            # 7. Gespeichertes Spiel ohne Datum: bleibt leer; Tag wählen setzt die Zeit von jetzt
            start(aendern="d.global.spiel_datum = '';")
            b.klick('#spielTitel')
            f = b.js(FELDER)
            pruefe((f['tag'], f['stunde'], f['minute']) == ('', '', ''), f'Spiel ohne Datum zeigt Startwerte: {f}')
            pruefe(b.js("document.getElementById('spiel_stunde').selectedOptions[0].text") == b.js("t('time_none')"), 'Spiel ohne Datum: Stunde ohne „––“')
            b.klick('#sfFertig')
            pruefe(gespeichert_datum() == '', f'Spiel ohne Datum: nach „Fertig“ {gespeichert_datum()!r}')
            if b.js("!!document.querySelector('#bereitListe .bereit-fehlt[data-punkt=datum]')"):
                b.klick("#bereitListe .bereit-fehlt[data-punkt=datum]")
            else:
                pruefe(False, 'Spiel ohne Datum: „Datum fehlt“ nicht angezeigt')
                b.js("oeffneSpielDialog('spiel_datum')")
            b.js('new Promise((r) => setTimeout(r, 600))')
            pruefe(b.js(OFFEN) and b.js('document.activeElement.id') == 'spiel_tag', f"Sprung zum Datum landet bei {b.js('document.activeElement.id')}")
            setze('spiel_tag', '2026-12-05')
            f = b.js(FELDER)
            pruefe((f['stunde'], f['minute']) == ('19', '45') and '' not in f['stunden'], f'Tag gewählt: Zeit {f}')
            b.klick('#sfFertig')
            pruefe(gespeichert_datum() == '2026-12-05T19:45', f'Tag gewählt: gespeichert {gespeichert_datum()!r}')
            b.klick('#spielTitel'); setze('spiel_tag', ''); b.klick('#sfFertig')
            pruefe(gespeichert_datum() == '', f'Tag gelöscht: gespeichert {gespeichert_datum()!r}, erwartet „“')

            # 8. Speicherformat aller gespeicherten Werte oben: „JJJJ-MM-TTTHH:MM“ (geprüft über die Vergleiche);
            #    hier zusätzlich: jede Wahl ergibt genau dieses Format
            start(aendern="d.global.spiel_datum = '2026-11-07T17:30';")
            for stunde, minute in (('00', '00'), ('23', '45'), ('07', '15')):
                b.klick('#spielTitel'); setze('spiel_stunde', stunde); setze('spiel_minute', minute); b.klick('#sfFertig')
                d = gespeichert_datum()
                pruefe(FORMAT.match(d) and d == f'2026-11-07T{stunde}:{minute}', f'Format {stunde}:{minute}: {d!r}')

            # 9. Grössen (iPad hoch/quer, Mac) und Sprachen
            for w, h, sprache in ((834, 1194, 'de'), (1194, 834, 'en'), (1440, 900, 'de'), (768, 1024, 'en')):
                start(sprache=sprache, w=w, h=h)
                b.klick('#spielTitel')
                m = b.js("""(() => { const zeile = document.getElementById('spiel_tag').closest('.sf-zeile').getBoundingClientRect();
                  return ['spiel_tag', 'spiel_stunde', 'spiel_minute'].map((id) => { const r = document.getElementById(id).getBoundingClientRect();
                    return { id, h: r.height, w: r.width, drin: r.left >= zeile.left - 0.5 && r.right <= zeile.right + 0.5 }; }); })()""")
                for e in m:
                    pruefe(e['h'] >= 43.5 and e['w'] >= 43.5 and e['drin'], f'{w}px: {e["id"]} zu klein oder abgeschnitten ({e})')
                namen = b.js("['spiel_tag', 'spiel_stunde', 'spiel_minute'].map((id) => document.getElementById(id).getAttribute('aria-label'))")
                soll = ['Datum', 'Stunde', 'Minute'] if sprache == 'de' else ['Date', 'Hour', 'Minute']
                pruefe(namen == soll, f'{w}px {sprache}: Bezeichnungen {namen}')
                b.taste('Escape')
            fehler += [f'JS-Fehler: {f}' for f in b.fehler if 'Update nicht möglich' not in f]
    finally:
        srv.shutdown()
    for f in fehler:
        print('FEHLER: ', f)
    print(f'Datum-Test: {len(fehler)} Fehler (Aufbau, neues Spiel, Ortszeit, Zurücksetzen, gespeichertes Spiel, 17:20, ohne Datum, Format, Grössen, DE/EN)')
    sys.exit(1 if fehler else 0)


if __name__ == '__main__':
    fuehre_aus(main)   # nach Verbindungsabbruch zu Chrome einmal von vorne (werkzeug.py)
