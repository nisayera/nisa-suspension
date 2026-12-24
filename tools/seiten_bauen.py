#!/usr/bin/env python3
"""Packt die Seiten, die der Logger selbst ausliefert, komprimiert in firmware/fahrwerk_logger/seiten.h.

- firmware/seite/logger.html            -> Startseite des Loggers (http://192.168.4.1)
- web/index.html + core.js + app.js     -> Auswertung direkt auf dem Logger (/auswertung), eine einzige Datei ohne Schriften

Aufruf:  python3 tools/seiten_bauen.py            schreibt seiten.h
         python3 tools/seiten_bauen.py --pruefen  meldet einen Fehler, wenn seiten.h nicht zum Quelltext passt
Nach jeder Änderung an logger.html oder an der Auswertung laufen lassen. Die Prüfung läuft in firmware/test/alles.py mit."""
import gzip, re, sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
ZIEL = WURZEL / 'firmware/fahrwerk_logger/seiten.h'


def knapp(t):
    """Einrückungen und Leerzeilen raus. Mehr nicht, den Rest erledigt gzip"""
    return '\n'.join(z.strip() for z in t.splitlines() if z.strip()) + '\n'


def logger():
    return knapp((WURZEL / 'firmware/seite/logger.html').read_text('utf-8'))


def auswertung():
    h = (WURZEL / 'web/index.html').read_text('utf-8')
    h = re.sub(r'<!--NUR-WEB-->.*?<!--/NUR-WEB-->', '', h, flags=re.S)                    # Links, die es auf dem Logger nicht gibt
    h = re.sub(r'@font-face\{[^}]*\}\n?', '', h)                                          # Schriften: 110 KB, der Logger nimmt die des Handys
    h = re.sub(r'<link rel="(manifest|icon|apple-touch-icon)"[^>]*>\n?', '', h).replace('<title>', '<link rel="icon" href="data:,"><title>', 1)
    for name in ('core.js', 'app.js'):
        js = (WURZEL / 'web' / name).read_text('utf-8')
        assert '</script' not in js, name
        teil = f'<script src="{name}"></script>'
        assert h.count(teil) == 1, name
        h = h.replace(teil, '<script>' + ('window.LOGGER=true;\n' if name == 'core.js' else '') + js + '</script>')
    return knapp(h)


def feld(name, text):
    d = gzip.compress(text.encode('utf-8'), 9, mtime=0)
    z = [','.join(str(b) for b in d[i:i + 64]) for i in range(0, len(d), 64)]
    return f'static const size_t {name}_LEN = {len(d)};   // entpackt {len(text.encode("utf-8"))} Byte\nstatic const uint8_t {name}[] PROGMEM = {{\n' + ',\n'.join(z) + '};\n', len(d)


def inhalt(kopf, name):
    m = re.search(r'static const uint8_t ' + name + r'\[\] PROGMEM = \{\n(.*?)\};', kopf, re.S)
    return gzip.decompress(bytes(int(x) for x in m[1].replace('\n', '').split(','))).decode('utf-8') if m else None


if __name__ == '__main__':
    seiten = {'SEITE_LOGGER': logger(), 'SEITE_AUSWERTUNG': auswertung()}
    if '--pruefen' in sys.argv:
        alt = ZIEL.read_text('utf-8') if ZIEL.exists() else ''
        falsch = [n for n, t in seiten.items() if inhalt(alt, n) != t]
        if falsch:
            sys.exit('seiten.h ist veraltet (' + ', '.join(falsch) + '). Bitte python3 tools/seiten_bauen.py ausführen.')
        print('seiten.h passt zum Quelltext')
    else:
        aus = '#pragma once\n// ERZEUGT von tools/seiten_bauen.py aus firmware/seite/ und web/, nicht von Hand ändern. Inhalt: gzip\n#include <Arduino.h>\n\n'
        for n, t in seiten.items():
            f, l = feld(n, t)
            aus += f + '\n'
            print(f'{n}: {len(t.encode("utf-8"))} -> {l} Byte')
        ZIEL.write_text(aus, 'utf-8')
