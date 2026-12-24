#!/usr/bin/env python3
"""
Fahrwerks-Telemetrie – Auswertung der RUN_xxxx.BIN-Dateien vom ESP32-Logger.

Aufruf:
    python3 auswertung.py RUN_0001.BIN                    # nur Winkel (ohne Kalibrierung)
    python3 auswertung.py RUN_0001.BIN --cal-hinten kal_hinten.csv
    python3 auswertung.py RUN_0001.BIN --cal-hinten kal_hinten.csv --hub 160

Kalibrier-CSV (Komma-getrennt, Kopfzeile egal):
    winkel_grad,radweg_mm
    212.4,0
    209.1,20
    ...
  Winkel = absoluter Wert von der Live-Seite (http://192.168.4.1), Radweg an der Achse gemessen.

Ausgabe: <datei>_auswertung.png und Kennzahlen im Terminal.
Benötigt: pip install numpy scipy matplotlib
"""
import argparse
import binascii
import struct
import sys
from pathlib import Path

import numpy as np
from scipy.signal import savgol_filter
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAW_INVALID = 0xFFFF
COUNTS = 4096


def lade_bin(pfad):
    daten = Path(pfad).read_bytes()
    if daten[:4] != b"SUSP":
        sys.exit(f"{pfad}: kein gültiges Logfile (Header fehlt)")
    version, rate = struct.unpack_from("<HH", daten, 4)
    maske = daten[8]
    if version > 4:
        sys.exit(f"{pfad}: Dateiformat {version} ist neuer als dieses Skript")
    if version >= 3:
        return lade_v3(daten, rate, maske)
    if version >= 2:
        # Version 2: 16 Byte je Datensatz, GPS- und Pin-Datensätze (Zeit 0xFFFFFFFF / 0xFFFFFFFE) werden hier übersprungen
        alle = np.frombuffer(daten[16:16 + (len(daten) - 16) // 16 * 16],
                             dtype=np.dtype([("t", "<u4"), ("h", "<u2"), ("v", "<u2"), ("ax", "<i2"), ("ay", "<i2"), ("az", "<i2"), ("rad", "<u2")]))
        roh = alle[alle["t"] < 0xFFFFFFFE]
    else:
        roh = np.frombuffer(daten[16:16 + (len(daten) - 16) // 8 * 8],
                            dtype=np.dtype([("t", "<u4"), ("h", "<u2"), ("v", "<u2")]))
    return rate, maske, roh


def entpacke(bits, n):
    """Ein gepacktes Stück (Typ 2, siehe docs/dateiformat.md): n Werte hinten, n Werte vorne."""
    s, o, aus = bin(int.from_bytes(b"\1" + bits, "big"))[3:], 0, []
    for _ in range(2):
        a = b = 16384
        w = []
        while len(w) < n:
            m, k = min(64, n - len(w)), int(s[o:o + 4], 2)
            o += 4
            if k == 15:
                w += [RAW_INVALID] * m
                b = a
                continue
            for _ in range(m):
                q = s.find("0", o, o + 12) - o
                if q < 0:
                    x = int(s[o + 12:o + 28], 2)
                    o += 28
                else:
                    o += q + 1 + k
                    z = q << k | (int(s[o - k:o], 2) if k else 0)
                    x = 2 * a - b + (-(z + 1) // 2 if z & 1 else z // 2)
                w.append(x)
                if x == RAW_INVALID:
                    b = a
                elif abs(x - 2 * a + b) > 2048:
                    a = b = x
                else:
                    a, b = x, a
        aus.append(np.array(w, "<u2"))
    return aus


def lade_v3(daten, rate, maske):
    """Version 3 und 4: 32 Byte Kopf, Seilzug-Kanäle als Position ab Nullpunkt, aus dem internen Speicher in Stücken."""
    if daten[20]:
        t, h, v, o = [], [], [], 32
        while o + 8 <= len(daten):
            us, n, typ = struct.unpack_from("<IHH", daten, o)
            o += 8
            if typ > 2:
                break
            if typ == 1:
                continue
            if typ == 2:
                laenge, pruef = struct.unpack_from("<HH", daten, o)
                bits = daten[o + 4:o + 4 + laenge]
                if len(bits) < laenge:
                    break
                if binascii.crc_hqx(bits, binascii.crc_hqx(daten[o - 8:o + 2], 0xFFFF)) == pruef:
                    hinten, vorne = entpacke(bits, n)
                    t.append(us + np.arange(n) * 1e6 / rate); h.append(hinten); v.append(vorne)
                o += 4 + laenge
                continue
            n = min(n, (len(daten) - o) // 4)
            w = np.frombuffer(daten, "<u2", n * 2, o).reshape(-1, 2)
            o += n * 4
            t.append(us + np.arange(n) * 1e6 / rate); h.append(w[:, 0]); v.append(w[:, 1])
        t, h, v = np.concatenate(t), np.concatenate(h), np.concatenate(v)
    else:
        alle = np.frombuffer(daten[32:32 + (len(daten) - 32) // 16 * 16],
                             dtype=np.dtype([("t", "<u4"), ("h", "<u2"), ("v", "<u2"), ("ax", "<i2"), ("ay", "<i2"), ("az", "<i2"), ("rad", "<u2")]))
        alle = alle[alle["t"] < 0xFFFFFFFE]
        t, h, v = alle["t"].astype(float), alle["h"], alle["v"]
    # gleichmäßiger Takt, Lücken linear überbrückt
    raster = np.arange(int(round((t[-1] - t[0]) * rate / 1e6)) + 1) * 1e6 / rate + t[0]
    kan = {}
    for name, roh, bit, off in (("h", h, 1, 16), ("v", v, 2, 18)):
        if not (maske & bit):
            continue
        ok = roh != RAW_INVALID
        if daten[15] & bit and ok.sum() >= 10:
            weg = (roh[ok].astype(float) - 16384) / COUNTS * struct.unpack_from("<H", daten, off)[0] / 100
            if np.median(weg) < -4 and np.mean((weg - weg.mean()) ** 3) <= 0:
                weg = -weg                                # Drehrichtung nie eingerichtet
            if np.percentile(weg, 1) < -15 or np.percentile(weg, 2) > 70:
                print("Hinweis: Der Weg liegt um etwa eine Rollenumdrehung (76 mm) daneben. Die Webseite korrigiert das automatisch.")
            kan[name] = np.interp(raster, t[ok], weg)
    if not kan:
        sys.exit("Kein eingerichteter Seilzug-Kanal in der Datei. Erst auf der Logger-Seite den Nullpunkt setzen, oder die Webseite benutzen.")
    return rate, maske, {"seilzug": kan}


def kanal_winkel(raw):
    """Rohwerte -> Winkel in Grad, ohne Sprung bei 0/360°, Lücken interpoliert."""
    raw = raw.astype(float)
    ok = raw != RAW_INVALID
    if ok.sum() < 10:
        return None
    idx = np.arange(len(raw))
    raw = np.interp(idx, idx[ok], raw[ok])
    rad = np.unwrap(raw / COUNTS * 2 * np.pi)
    winkel = np.degrees(rad)
    # zurück in den Bereich, in dem auch die Live-Seite misst (Median in 0..360)
    winkel -= 360.0 * np.floor(np.median(winkel) / 360.0)
    return winkel, (~ok).sum()


def lade_kal(pfad):
    w, r = [], []
    for zeile in Path(pfad).read_text().splitlines():
        teile = zeile.replace(";", ",").split(",")
        try:
            w.append(float(teile[0])); r.append(float(teile[1]))
        except (ValueError, IndexError):
            continue
    if len(w) < 2:
        sys.exit(f"{pfad}: mindestens 2 Kalibrierpunkte nötig")
    w, r = np.array(w), np.array(r)
    # Punkte in Eingabereihenfolge entwickeln, falls die Messung über 0°/360° läuft
    w = np.degrees(np.unwrap(np.radians(w)))
    reihenfolge = np.argsort(w)
    w, r = w[reihenfolge], r[reihenfolge]
    if not (np.all(np.diff(r) > 0) or np.all(np.diff(r) < 0)):
        print(f"Warnung: {pfad} ist nicht monoton – Punkte prüfen")
    return w, r


def winkel_zu_weg(winkel, kal):
    w, r = kal
    # Messung um volle 360° verschieben, bis sie zum Kalibrierbereich passt
    winkel = winkel - 360.0 * np.round((np.median(winkel) - w.mean()) / 360.0)
    if winkel.min() < w.min() - 2 or winkel.max() > w.max() + 2:
        print("Hinweis: Messwerte liegen außerhalb der Kalibrierpunkte – wird linear extrapoliert")
    # lineare Extrapolation an den Rändern
    weg = np.interp(winkel, w, r)
    lo, hi = winkel < w[0], winkel > w[-1]
    if lo.any():
        weg[lo] = r[0] + (winkel[lo] - w[0]) * (r[1] - r[0]) / (w[1] - w[0])
    if hi.any():
        weg[hi] = r[-1] + (winkel[hi] - w[-1]) * (r[-1] - r[-2]) / (w[-1] - w[-2])
    return weg


def geschwindigkeit(weg, rate, fenster_ms=15):
    """Ableitung mit Savitzky-Golay-Filter (glättet und differenziert in einem Schritt)."""
    n = max(5, int(rate * fenster_ms / 1000) | 1)
    return savgol_filter(weg, n, 2, deriv=1, delta=1.0 / rate)


def auswerten(name, weg, einheit, rate, hub, schwelle):
    erg = {"name": name, "weg": weg}
    erg["max"] = weg.max()
    erg["mittel"] = weg.mean()
    erg["p95"] = np.percentile(weg, 95)
    if hub:
        erg["durchschlaege"] = int(np.sum(np.diff((weg >= 0.97 * hub).astype(int)) == 1))
    v = geschwindigkeit(weg, rate)
    erg["v"] = v
    druck, zug = v[v > 0], v[v < 0]
    erg["v_druck_mittel"] = druck.mean() if len(druck) else 0
    erg["v_zug_mittel"] = zug.mean() if len(zug) else 0
    erg["v_druck_max"] = druck.max() if len(druck) else 0
    erg["v_zug_max"] = zug.min() if len(zug) else 0
    if einheit == "mm":
        erg["anteil_hs_druck"] = 100 * np.mean(druck > schwelle) if len(druck) else 0
        erg["anteil_hs_zug"] = 100 * np.mean(zug < -schwelle) if len(zug) else 0
    return erg


def main():
    ap = argparse.ArgumentParser(description="Auswertung Fahrwerks-Telemetrie")
    ap.add_argument("datei")
    ap.add_argument("--cal-hinten", help="Kalibrier-CSV Hinterbau (Winkel -> Radweg)")
    ap.add_argument("--cal-vorne", help="Kalibrier-CSV Gabel (Winkel -> Federweg)")
    ap.add_argument("--hub", type=float, help="max. Federweg hinten in mm (für Durchschläge)")
    ap.add_argument("--hub-vorne", type=float, help="max. Federweg vorne in mm")
    ap.add_argument("--hs-schwelle", type=float, default=150.0,
                    help="Grenze Low-/High-Speed in mm/s (Standard 150)")
    ap.add_argument("--start", type=float, default=0.0, help="Ausschnitt ab Sekunde")
    ap.add_argument("--ende", type=float, help="Ausschnitt bis Sekunde")
    a = ap.parse_args()

    rate, maske, roh = lade_bin(a.datei)
    seilzug = roh["seilzug"] if isinstance(roh, dict) else None
    laenge = len(next(iter(seilzug.values()))) if seilzug else len(roh)
    if laenge < rate:
        sys.exit("Aufnahme kürzer als 1 s – nichts auszuwerten")
    t = np.arange(laenge) / rate if seilzug else roh["t"].astype(float) / 1e6

    dt = np.diff(t)
    print(f"Datei: {a.datei}")
    print(f"Dauer: {t[-1]:.1f} s · {laenge} Samples · Soll {rate} Hz · Ist {1/np.median(dt):.0f} Hz")
    luecken = np.sum(dt > 2.5 / rate)
    if luecken:
        print(f"Warnung: {luecken} Zeitlücken > {2.5/rate*1000:.1f} ms (SD-Karte zu langsam?)")

    sel = t >= a.start
    if a.ende:
        sel &= t <= a.ende
    t = t[sel]

    kanaele = []
    for key, name, cal, hub in (("h", "Hinten", a.cal_hinten, a.hub), ("v", "Vorne", a.cal_vorne, a.hub_vorne)):
        if seilzug is not None:                          # Position steht schon in mm in der Datei (hinten: Dämpferhub)
            if key in seilzug:
                titel = "Dämpferhub" if key == "h" else "Gabel"
                kanaele.append((auswerten(titel, seilzug[key][sel], "mm", rate, hub, a.hs_schwelle), "mm", hub))
            continue
        res = kanal_winkel(roh[key])
        if res is None:
            continue
        winkel, fehl = res
        winkel = winkel[sel]
        if fehl:
            print(f"{name}: {fehl} ungültige Samples interpoliert")
        if cal:
            weg, einheit = winkel_zu_weg(winkel, lade_kal(cal)), "mm"
        else:
            weg, einheit = winkel - winkel.min(), "°"   # ohne Kalibrierung: Winkel relativ zum Minimum
            print(f"{name}: keine Kalibrierung – zeige Winkel. Achtung: Richtung evtl. invertiert.")
        kanaele.append((auswerten(name, weg, einheit, rate, hub, a.hs_schwelle), einheit, hub))

    if not kanaele:
        sys.exit("Keine gültigen Sensordaten in der Datei")

    # ---- Kennzahlen ----
    for e, einheit, hub in kanaele:
        print(f"\n== {e['name']} ==")
        print(f"  max. Weg:        {e['max']:.1f} {einheit}" + (f"  ({100*e['max']/hub:.0f} % von {hub:.0f})" if hub else ""))
        print(f"  Mittelwert:      {e['mittel']:.1f} {einheit}")
        print(f"  95%-Perzentil:   {e['p95']:.1f} {einheit}")
        if "durchschlaege" in e:
            print(f"  Durchschläge:    {e['durchschlaege']}  (≥97 % Hub)")
        print(f"  Druckstufe v:    Ø {e['v_druck_mittel']:.0f} · max {e['v_druck_max']:.0f} {einheit}/s")
        print(f"  Zugstufe v:      Ø {e['v_zug_mittel']:.0f} · max {e['v_zug_max']:.0f} {einheit}/s")
        if "anteil_hs_druck" in e:
            print(f"  High-Speed-Anteil: Druck {e['anteil_hs_druck']:.0f} % · Zug {e['anteil_hs_zug']:.0f} %  (Grenze {a.hs_schwelle:.0f} mm/s)")

    if len(kanaele) == 2 and kanaele[0][1] == kanaele[1][1] == "mm" and a.hub and a.hub_vorne:
        h = kanaele[0][0]["mittel"] / a.hub * 100
        v = kanaele[1][0]["mittel"] / a.hub_vorne * 100
        print(f"\nBalance (mittlerer Federweg in %): vorne {v:.0f} % · hinten {h:.0f} %")

    # ---- Diagramme ----
    n = len(kanaele)
    fig, ax = plt.subplots(n, 3, figsize=(16, 4.2 * n), squeeze=False,
                           gridspec_kw={"width_ratios": [2.2, 1, 1]})
    for i, (e, einheit, hub) in enumerate(kanaele):
        ax[i, 0].plot(t, e["weg"], lw=0.6)
        ax[i, 0].set_title(f"{e['name']} – Federweg über Zeit")
        ax[i, 0].set_xlabel("Zeit [s]"); ax[i, 0].set_ylabel(f"Weg [{einheit}]")
        ax[i, 0].grid(alpha=0.3)

        ax[i, 1].hist(e["weg"], bins=40, weights=np.full(len(e["weg"]), 100 / len(e["weg"])))
        ax[i, 1].set_title("Federweg-Histogramm")
        ax[i, 1].set_xlabel(f"Weg [{einheit}]"); ax[i, 1].set_ylabel("Zeitanteil [%]")
        if hub:
            ax[i, 1].axvline(hub, color="r", ls="--", lw=1)

        v = e["v"]
        grenze = np.percentile(np.abs(v), 99.5)
        ax[i, 2].hist(v[np.abs(v) <= grenze], bins=60,
                      weights=np.full(np.sum(np.abs(v) <= grenze), 100 / len(v)))
        ax[i, 2].set_title("Geschwindigkeit (+ Druck / − Zug)")
        ax[i, 2].set_xlabel(f"v [{einheit}/s]"); ax[i, 2].set_ylabel("Zeitanteil [%]")
        if einheit == "mm":
            for x in (-a.hs_schwelle, a.hs_schwelle):
                ax[i, 2].axvline(x, color="gray", ls=":", lw=1)
        ax[i, 2].axvline(0, color="k", lw=0.8)

    fig.tight_layout()
    out = Path(a.datei).with_name(Path(a.datei).stem + "_auswertung.png")
    fig.savefig(out, dpi=110)
    print(f"\nDiagramm gespeichert: {out}")


if __name__ == "__main__":
    main()
