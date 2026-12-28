# Macskattintó – asztali macska-kurzor

<p align="center">
  <img src="docs/demo.gif" alt="Macskattintó bemutató" width="420">
</p>

Egy kis Windows-os program: a macska az egérmutató helyén jelenik meg, követi a kurzort,
kattintásra mancsot üt, húzásra nyújtózkodik (vagy félreállva ül és vár), görgetésre előre/hátra
bukfencezik, simogatásra dorombol, körözésre megszédül, pihenésre leül és elalszik (`Zzz`).
Python 3 + Pillow + Win32 `ctypes` — böngészőmotor és külső futtatókörnyezet nélkül.

## Letöltés és indítás

### Kész Windows-csomag (ajánlott)
1. Töltsd le a legfrissebb `Macskattinto-Setup-*.exe` telepítőt (ajánlott, magyar nyelvű, adminjog nélkül telepíthető) vagy a `macskattinto-*-win64.zip` hordozható csomagot a [Releases](https://github.com/farkasszte/macskattinto/releases) oldalról.
2. Telepítés (vagy kicsomagolás) után indítsd el a `Macskattinto.exe`-t — a **6 CC BY 4.0** induló kisállat-csomag már benne van a `pets/` mappában.
   - Tartalmazott cicák: **Vörös**, **Tarka**, **Sziámi**, **Szmoking**, **Ezüst**, **Fehér** (mind 8 irány × 16 animáció; a `roll` helytakarékosan `down`/`up` irányban).
   - Ha további `pets/<id>/` csomagokat teszel a `pets/` mappába, a panel automatikusan megjeleníti őket (nincs üres vagy nem működő gomb).

### Forráskódból indítás
1. Klónozd vagy töltsd le a repót, és másold mellé a `pets/` mappát a Release ZIP-ből.
2. Telepítsd a Pillow-t (ha még nincs meg):
   ```powershell
   py -3 -m pip install pillow
   ```
3. Indítás: dupla klikk a `run.bat`-ra, vagy `pyw -3 app.py` / `pythonw app.py`.

Egy példány futhat egyszerre (named mutex).
- **Kilépés:** tálcaikon jobb klikk → *Kilépés*, vagy a beállítás-panel alján lévő *Kilépés* gomb.
- **Megjelenít / elrejt:** `Ctrl+Alt+C` (a panelen átállítható), vagy dupla klikk a tálcaikonon.
- **Beállítások:** bal klikk a tálcaikonon (vagy jobb klikk → *Beállítások…*).

## Beállítások

<p align="center">
  <img src="docs/panel-light.png" alt="Világos beállítás-panel" width="320">
  &nbsp;&nbsp;
  <img src="docs/panel-dark.png" alt="Sötét beállítás-panel" width="320">
</p>

A panel automatikusan követi a Windows világos / sötét témáját.

## Mit tud

- **8 irányú macska**, minden animáció mind a 8 nézetben (a `roll` görgetésirány szerint `down` / `up` irányban).
- **Rugalmas követés és távolság:** séta és futás hiszterézissel, 60–240+ Hz monitorfrissítéshez igazított ütemezés, *Közel / Közepes / Távol* követési távolság.
- **Okos zavarás-védelem (*Szöveg fölött*):** *Marad* / *Félreáll* / *Elbújik* módok szöveg (`ibeam`) és átméretező (`system`) kurzor fölött sorköz-hiszterézissel (`0,45 s`), plusz automatikus ülve várakozás szöveg fölül indított húzáskor.
- **Rejtett rendszerkurzor (alapból):** a macska áll a kurzor helyén; `hand` és `ibeam` fölött kontrasztos saját jelölőt rajzol, `Win+Tab` / `Alt+Tab` / Start / Értesítések alatt visszaállítja a rendszerkurzort és elrejti a macskát, egyedi/rejtett játék-kurzoroknál pedig félreáll.
- **Kattintás / hosszú nyomás:** bal klikk → bal mancs, jobb → jobb mancs, középső → mindkét mancs.
- **Húzásmód választható:** *Nyújtózkodás* (`stretch`) vagy *Üljön és várjon* (`sit`).
- **Görgetés:** a görgő tempójával előre (`up`) / hátra (`down`) bukfencezik (`roll`), egész fordulatnál áll meg.
- **Simogatás & körözés:** gyengéd oda-vissza mozgatás a macskán → `purr_and_turn` (szívecskékkel); ~2 kör a macska körül vagy gyors rázás → `spin_and_fall` (keringő csillagokkal).
- **Csökkentett mozgás:** kikapcsolja a `spin`/`roll`/`purr` animációkat és a lebegő effekteket.
- **Pihenés & alvás:** 1 mp után leül, 2,2 mp után lefekszik, majd alszik (`Zzz`). Hosszú alvás után ébredéskor nyávog egyet.
- **Sarokban pihenés és egyedi hely:** 4 sarok (*Bal f. / Jobb f. / Bal l. / Jobb l.*) vagy tetszőleges *Egyedi* pozíció a képernyőn.
- **Elrejtés képernyőképről / képernyőmegosztásról** (`WDA_EXCLUDEFROMCAPTURE`, Windows 10/11).
- **Jelölők:** Mancs, Pont, Nyíl (a rendszerkurzorból futásidőben kinyerve), Lézer, Gombolyag, Halacska — a saját beállítás-panelen is élőben váltanak (`WM_SETCURSOR → SetCursor(None)`).
- **Indulás a Windows-zal**, választható gyorsbillentyű (ütközésjelzéssel), többmonitoros DPI támogatás, kézi *Frissítés keresése…* a tálcamenüben.

## Felépítés

| fájl / mappa | mi ez |
|---|---|
| `app.py` | vékony belépési pont és kompatibilitási re-export shim |
| `macskattinto/config.py` | útvonalak, alapértelmezések, validáció, atomikus `config.json` mentés (`APPDATA` fallbackkel), autostart, Windows téma |
| `macskattinto/win32.py` | Win32 `ctypes` kötés, DPI/monitor, kurzor-rejtés/-felismerés, overlay-észlelés, `LayeredWindow` |
| `macskattinto/sprites.py` | sprite-csíkok, LRU cache-ek, játék- és kontextus-jelölők, `Marker` |
| `macskattinto/brain.py` | `Press` dataclass és `Brain` állapotgép (követés, kattintás, húzás, görgetés, simogatás, körözés, alvás) |
| `macskattinto/effects.py` | csomag-független effektek (`Zzz`, szívecske, csillag) |
| `macskattinto/panel.py` | grafikus beállítás-panel (automatikus világos/sötét téma, kattintható GitHub link) |
| `macskattinto/updater.py` | kézi GitHub Release frissítés-ellenőrzés (stdlib, háttérszál) |
| `macskattinto/app.py` | `App` osztály, lockolt ticker-szál, tálcamenü, hook, leállítás |
| `installer/macskattinto.iss` | magyar/angol Inno Setup `.exe` telepítő |
| `assets/dot.png`, `assets/paw.png` | saját rajzolt alap jelölők |
| `tests/test_core.py` | `pets/` nélküli egységtesztek (CI-ban is futnak) |
| `research/` | viselkedés-szimulációk és tesztek (`behavior_test.py`, `sim.py`, `live_test.py`) |

## Tesztelés

```powershell
python -m unittest tests/test_core.py -v
```

*(Ha `pets/` csomagok is jelen vannak helyben: `python research/behavior_test.py` és `python research/sim.py`.)*

## Licenc és kredit

- **A programkód** MIT licencű ([LICENSE](LICENSE)).
- **CC BY 4.0 kisállat-csomag (Release / telepítő):**
  - *Toon Cat FREE* by [Omabuarts Studio](https://sketchfab.com/omabuarts) ([Sketchfab](https://sketchfab.com/3d-models/toon-cat-free-b2bd1ee7858444bda366110a2d960386))
  - Licenc: [Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)
  - A 6 bunda-változat (Vörös, Tarka, Sziámi, Szmoking, Ezüst, Fehér) analitikus Blender shaderrel és procedurális rig-animációkkal készült ebből a modellből.
- **Inspiráció:** [Bitan Paul – Cat Cursor](https://www.catcursor.space/) és [PawCursor](https://github.com/miniongk/PawCursor).
- **Harmadik felek:** Python (PSF), Pillow (HPND).
