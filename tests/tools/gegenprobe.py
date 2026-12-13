"""Gegenproben: Fällt ein Test auf, wenn die App kaputt ist? – immer in einer temporären Kopie, nie im Arbeitsordner.

Jede Gegenprobe kopiert das ganze Repo (mit .git, ohne Ergebnisse) in einen temporären Ordner, baut dort absichtlich
einen Fehler ein und startet den Test in der Kopie. Der Test MUSS dann rot werden (Abbruchcode 1) und die erwartete
Meldung zeigen. Der Arbeitsordner bleibt unberührt (wird am Ende geprüft).

Aufruf:   python3 tests/tools/gegenprobe.py               (alle)
          python3 tests/tools/gegenprobe.py system-vermerk animation-druck
          python3 tests/tools/gegenprobe.py --liste
Neue Gegenprobe: unten in GEGENPROBEN eintragen (Datei, alter Text, neuer Text – der alte Text muss vorkommen;
oder Datei und Funktion, die den ganzen Text umbaut, z. B. nummer_wie_referenz).
Abbruchcode 1, wenn eine Gegenprobe nicht anschlägt oder veraltet ist.
"""
import hashlib
import os
import shutil
import re
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HIER, '..', '..'))
sys.path.insert(0, HIER)
from werkzeug import REFERENZ  # noqa: E402

VERSION = re.compile(r'\?v=(\d+)"')


def nummer_wie_referenz(text):
    """Setzt jede ?v= in index.html auf die Nummer des Referenzstands (stand-etappe-2) – egal, wie hoch die aktuelle
    ist. Gibt None zurück, wenn keine Nummer zu finden ist (Gegenprobe veraltet)."""
    alt = subprocess.run(['git', '-C', REPO, 'show', f'{REFERENZ}:index.html'], check=True, capture_output=True, text=True).stdout
    nummern = set(VERSION.findall(alt))
    if len(nummern) != 1 or not VERSION.search(text):
        return None
    return VERSION.sub(f'?v={nummern.pop()}"', text)

# name: (Test, [(Datei, alter Text, neuer Text) oder (Datei, Funktion)], erwartete Meldung, Beschreibung[, erwarteter Abbruchcode])
# Abbruchcode Standard 1 (Test muss rot werden). 0 nur für Gegenproben, die zeigen, dass ein Verbindungsabbruch allein
# einmal wiederholt wird (grün MIT Hinweis – die erwartete Meldung ist dann der Hinweis).
ABBRUCH_LIGA = ('tests/tools/liga-test.py',
                '            # 1b. Grau ohne Wahl wie die Platzhalter',
                "            if not getattr(sys, '_gegenprobe_abbruch', False):   # Gegenprobe: Chrome einmal hart beenden\n"
                "                sys._gegenprobe_abbruch = True\n"
                "                b.proc.kill(); b.proc.wait()\n"
                '            # 1b. Grau ohne Wahl wie die Platzhalter')
ANTWORT_SW = "    ok = M['done'].wait(240); p.kill()"
GEGENPROBEN = {
    'kunstsprache-feste-texte': ('kunstsprache-test.py', [
        ('index.html', '<p class="sf-hinweis sf-hinweis-info" id="sfAltHinweis" hidden></p>',
         '<p class="sf-hinweis sf-hinweis-info" id="sfAltHinweis" hidden></p><p>Szene</p>'),
        ('index.html', 'id="spiel_ort" data-i18n-placeholder="ph_arena" placeholder=""', 'id="spiel_ort" placeholder="Halle eingeben"'),
        ('js/stats.js', 'function initStatistik() {',
         "function initStatistik() {\n  document.getElementById('seasonStatsView').insertAdjacentHTML('beforeend', '<span>Durchschnitt</span>');"),
    ], 'Halle eingeben', 'feste Texte in HTML, Platzhalter und JavaScript'),
    'druck-supervisor': ('druck-test.py', [
        ('tests/tools/druck-test.py', "            b.klick('#sfFertig')\n            b.fenster(794, 1123, druck=True)\n            sup =",
         "            b.js('aktualisiereSpielTitel = () => {}'); b.klick('#sfFertig')\n            b.fenster(794, 1123, druck=True)\n            sup ="),
    ], 'Supervisor nicht aktualisiert', 'Titelzeile nach „Spiel bearbeiten“ nicht nachgeführt'),
    'animation-druck': ('animation-test.py', [
        ('js/bewegung.js', '    if (anteil >= 1 || imDruck()) {', '    if (anteil >= 1) {'),
        ('js/bewegung.js', "  window.addEventListener('beforeprint', zaehlerFertig);", ''),
        ('js/bewegung.js', "  if (druck.addEventListener) druck.addEventListener('change', (e) => { if (e.matches) zaehlerFertig(); });", ''),
    ], 'Druck zeigt', 'Druck mitten im Hochzählen ohne Absicherung'),
    'animation-bearbeiten': ('animation-test.py', [
        ('js/bewegung.js', '  if (!reiterWechsel || wert === null', '  if (wert === null'),
    ], 'Bearbeiten: Score springt nicht sofort', 'Score zählt auch beim Bearbeiten hoch'),
    'system-vermerk': ('system-test.py', [
        ('js/storage.js', '  if (!raw) gameData.global = { ...(gameData.global || {}), system_typ: currentSystem };\n', ''),
    ], 'Nach Neuladen', 'neues Spiel ohne sofort vermerktes System (Bewertung verschwindet)'),
    'wechsel-altdaten': ('wechsel-test.py', [
        ('js/storage.js', '  currentSystem = raw ? SYSTEM_OHNE_ANGABE : startSystem();', '  currentSystem = startSystem();'),
    ], 'Alte Daten ohne System', 'alte Daten ohne Systemangabe nicht mehr 4-Mann'),
    'wechsel-speicherschluessel': ('wechsel-test.py', [
        ('js/storage.js', "'referee_multi_supervision_data'", "'referee_daten_neu'"),
    ], 'Bewertung', 'neuer Stand liest unter anderem Speicherschlüssel'),
    'wechsel-ohne-erhoehung': ('wechsel-test.py', [
        ('js/app.js', '// Start der App und Service Worker', '// Start der App und Service Worker (Gegenprobe: geändert ohne erhöhte ?v=)'),
        ('index.html', nummer_wie_referenz),   # geänderter Code, Nummer wie stand-etappe-2: ohne Erhöhung
    ], 'Update würde blockiert', 'neuer Code mit derselben ?v= wie stand-etappe-2'),
    'wechsel-datum-alte-art': ('wechsel-test.py', [
        ('tests/tools/wechsel-test.py', "        setze('spiel_tag', '2026-11-07'); setze('spiel_stunde', '17'); setze('spiel_minute', '30')\n",
         "        setze('spiel_datum', '2026-11-07T17:30', 'input')\n"),
    ], 'Spieldatum', 'Weg ab stand-2026-12-13: Datum ins versteckte Feld statt über Tag/Stunde/Minute („Fertig“ überschreibt es)'),
    'score-spalte-alte-regel': ('score-test.py', [
        ('js/layout.js', "  wurzel.setProperty('--spalte-oben', Math.floor(Math.min(normal, window.innerHeight - hoehe - 12)) + 'px');",
         "  wurzel.setProperty('--spalte-oben', normal + 'px');"),
    ], 'nicht richtig', 'rechte Spalte bleibt immer oben stehen (unteres Ende unerreichbar)'),
    'liga-startwert': ('liga-test.py', [
        ('js/storage.js', "  if (!raw) gameData.global.spiel_liga = '';\n", ''),
    ], 'neues Spiel Liga', 'neues Spiel wieder mit „National League“ statt ohne Liga'),
    'liga-sperre': ('liga-test.py', [
        ('index.html', '<option value="" disabled data-i18n="league_choose">', '<option value="" data-i18n="league_choose">'),
    ], 'nicht gesperrt', '„Liga wählen …“ wieder wählbar'),
    'liga-fenster-hinweis': ('liga-test.py', [
        ('js/spiel.js', "  document.getElementById('sfLigaHinweis').hidden = !!document.getElementById('spiel_liga').value;\n", ''),
    ], 'Hinweis im Fenster bleibt', 'Hinweis im Fenster verschwindet nach der Wahl nicht'),
    'liga-grau': ('liga-test.py', [
        ('js/spiel.js', "  document.getElementById('spiel_liga').classList.toggle('sf-leer', !document.getElementById('spiel_liga').value);   // „Liga wählen …“ grau\n", ''),
    ], 'nicht grau wie die Platzhalter', '„Liga wählen …“ nicht grau'),
    'liga-hinweis-unter-karte': ('liga-test.py', [
        ('index.html', '        <p class="sf-hinweis sf-hinweis-feld" id="sfLigaHinweis" data-i18n="hint_league">Liga fehlt – Sichern trotzdem möglich</p>\n', ''),
        ('index.html', '      <p class="sf-hinweis sf-hinweis-info" id="sfAltHinweis" hidden></p>',
         '      <p class="sf-hinweis" id="sfLigaHinweis" data-i18n="hint_league">Liga fehlt – Sichern trotzdem möglich</p>\n'
         '      <p class="sf-hinweis sf-hinweis-info" id="sfAltHinweis" hidden></p>'),
    ], 'nicht direkt unter dem Feld Liga', 'Hinweis wieder unter der ganzen Karte statt unter dem Feld'),
    'platzhalter-kontrast': ('bereiche-test.py', [
        ('css/app.css', '::placeholder { color: var(--secondary); opacity: 1; }\n', ''),
    ], 'Platzhalter unter 4.5:1', 'Platzhalter wieder in der Standardfarbe des Browsers'),
    'verbindungsabbruch-wiederholt': ('liga-test.py', [ABBRUCH_LIGA],
        'Hinweis: 1 Wiederholung nach Verbindungsabbruch', 'Chrome bricht einmal ab: Test wiederholt, grün mit Hinweis', 0),
    'verbindungsabbruch-mit-fehler': ('liga-test.py', [ABBRUCH_LIGA,
        ('js/storage.js', "  if (!raw) gameData.global.spiel_liga = '';\n", '')],
        'nicht wiederholt', 'echter Fehler, danach Abbruch: rot, keine Wiederholung'),
    'sw-keine-antwort-einmal': ('sw-test.py', [
        ('tests/tools/sw-test.py', ANTWORT_SW,
         "    ok = (M['done'].wait(240) if getattr(sys, '_gp', False) else setattr(sys, '_gp', True)); p.kill()")],
        'Hinweis: 1 Wiederholung nach Verbindungsabbruch', 'Szenario antwortet einmal nicht: wiederholt, grün mit Hinweis', 0),
    'sw-keine-antwort-immer': ('sw-test.py', [
        ('tests/tools/sw-test.py', ANTWORT_SW,
         "    ok = M['done'].wait(240) if sc != 'offline' else False; p.kill()")],
        'auch bei der Wiederholung', 'Szenario antwortet nie: rot (vorher grün mit „TIMEOUT“)'),
    'datum-utc': ('datum-test.py', [
        ('js/spiel.js', "  return { tag: `${d.getFullYear()}-${zwei(d.getMonth() + 1)}-${zwei(d.getDate())}`,\n    stunde: zwei(d.getHours()),",
         "  return { tag: d.toISOString().slice(0, 10),\n    stunde: zwei(d.getUTCHours()),"),
    ], 'Ortszeit', 'Startwerte aus toISOString() (UTC) statt aus der Ortszeit'),
    'datum-alte-minute': ('datum-test.py', [
        ('js/spiel.js', "  const liste = !wahl || werte.includes(wahl) ? werte.slice() : [...werte, wahl].sort();",
         "  const liste = werte.slice();"),
    ], '17:20', 'alte Minute 20 fehlt in der Auswahl'),
    'datum-startwert-gespeichert': ('datum-test.py', [
        ('js/spiel.js', "  const neu = !g.spiel_paarung && !g.spiel_datum;", "  const neu = !g.spiel_datum;"),
    ], 'Spiel ohne Datum zeigt Startwerte', 'Startwerte auch bei einem gespeicherten Spiel ohne Datum'),
    'datum-startwert-vor-fertig': ('datum-test.py', [
        ('js/spiel.js', "  zeigeDatumZeit(anzeige);\n", "  zeigeDatumZeit(anzeige);\n  if (neu) document.getElementById('spiel_datum').value = `${anzeige.tag}T${anzeige.stunde}:${anzeige.minute}`;\n"),
    ], 'nach Abbrechen Datum gespeichert', 'Startwerte schon beim Öffnen im versteckten Feld (Abbrechen übernimmt sie)'),
    'dateiwahl-display-none': ('dateiwahl-test.py', [
        ('index.html', 'id="kaderDatei" class="datei-feld"', 'id="kaderDatei" class="datei-feld" hidden'),
    ], 'display: none', 'Dateifeld wieder display: none'),
}


def fingerabdruck(ordner):
    """Prüfsumme aller Dateien im Arbeitsordner (ohne Ergebnisse) – muss vorher und nachher gleich sein."""
    h = hashlib.sha256()
    for wurzel, ordnerliste, dateien in os.walk(ordner):
        ordnerliste[:] = sorted(d for d in ordnerliste if d not in ('ergebnisse', '__pycache__', '.git'))
        for d in sorted(dateien):
            p = os.path.join(wurzel, d)
            h.update(p.encode())
            h.update(open(p, 'rb').read())
    return h.hexdigest()


def gegenprobe(name):
    test, aenderungen, erwartet, _, *rest = GEGENPROBEN[name]
    soll_code = rest[0] if rest else 1
    kopie = tempfile.mkdtemp(prefix='gegenprobe-')
    try:
        shutil.copytree(REPO, kopie, dirs_exist_ok=True, ignore=shutil.ignore_patterns('ergebnisse', '__pycache__'))
        for datei, *aenderung in aenderungen:
            p = os.path.join(kopie, datei)
            s = open(p, encoding='utf-8').read()
            if len(aenderung) == 1:   # Funktion: bekommt den Text, gibt den neuen zurück (None = nicht anwendbar)
                neu_text = aenderung[0](s)
                if neu_text is None:
                    return False, f'veraltet: {aenderung[0].__name__} in {datei} nicht anwendbar – Gegenprobe anpassen'
            else:
                alt, neu = aenderung
                if alt not in s:
                    return False, f'veraltet: Text in {datei} nicht gefunden – Gegenprobe anpassen'
                neu_text = s.replace(alt, neu)
            open(p, 'w', encoding='utf-8').write(neu_text)
        r = subprocess.run([sys.executable, os.path.join(kopie, 'tests', 'tools', test)], capture_output=True, text=True, cwd=kopie)
        letzte = (r.stdout.strip().splitlines() or [''])[-1]
        if r.returncode != soll_code:
            return False, (f'schlägt NICHT an (Abbruchcode {r.returncode}): {letzte[:90]}' if soll_code == 1 else
                           f'Abbruchcode {r.returncode} statt {soll_code}: {letzte[:90]}')
        if soll_code == 0:
            return (erwartet in r.stdout,
                    f'grün mit Hinweis („{erwartet}“)' if erwartet in r.stdout else f'grün, aber ohne den Hinweis „{erwartet}“')
        if erwartet not in r.stdout:
            stderr = (r.stderr.strip().splitlines() or [''])[-1]   # z. B. abgebrochene Verbindung zum Test-Chrome
            return False, f'rot, aber ohne die erwartete Meldung „{erwartet}“: {letzte[:90]}' + (f' [stderr: {stderr[:120]}]' if stderr else '')
        anzahl = sum(1 for z in r.stdout.splitlines() if z.startswith('FEHLER'))
        return True, f'schlägt an ({anzahl} Fehler, u. a. „{erwartet}“)'
    finally:
        shutil.rmtree(kopie, ignore_errors=True)


def main():
    if '--liste' in sys.argv:
        for n, (t, _, _, beschr, *_) in GEGENPROBEN.items():
            print(f'{n:<28} {t:<20} {beschr}')
        return
    namen = [a for a in sys.argv[1:] if not a.startswith('--')] or list(GEGENPROBEN)
    vorher = fingerabdruck(REPO)
    ergebnisse = []
    for n in namen:
        ok, text = gegenprobe(n)
        ergebnisse.append(ok)
        print(f"{'ok    ' if ok else 'FEHLER'} {n:<28} {text}")
    unberuehrt = fingerabdruck(REPO) == vorher
    print(f'Arbeitsordner unverändert: {"ja" if unberuehrt else "NEIN"}')
    print(f'Gegenproben: {sum(ergebnisse)} von {len(ergebnisse)} schlagen an')
    sys.exit(0 if all(ergebnisse) and unberuehrt else 1)


if __name__ == '__main__':
    main()
