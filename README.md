# Macskattintó – asztali macska-kurzor

Egy kis Windows-os program: a macska az egérmutató helyén jelenik meg, követi a kurzort,
kattintásra mancsot üt, húzásra nyújtózkodik (vagy félreállva ül és vár), görgetésre bukfencezik,
simogatásra dorombol, körözésre megszédül, pihenésre leül és elalszik (`Zzz`).
Python 3 + Pillow + Win32 `ctypes` — böngészőmotor és külső futtatókörnyezet nélkül.

## Letöltés és indítás

### Kész Windows-csomag (ajánlott)
1. Töltsd le a legfrissebb `Macskattinto-Setup-*.exe` telepítőt (ajánlott) vagy a `macskattinto-*-win64.zip` hordozható csomagot a [Releases](https://github.com/farkasszte/macskattinto/releases) oldalról.
2. Telepítés után (vagy kicsomagolás után) indítsd el a `Macskattinto.exe`-t (a **CC BY 4.0** induló kisállat-csomag már benne van a `pets/` mappában).
   - Tartalmazott cicák: **Vörös**, **Tarka**, **Sziámi**, **Szmoking**, **Ezüst** (mind 8 irány × 16 animáció).
   - Ha további `pets/<id>/` csomagokat teszel a `pets/` mappába, a panel automatikusan megjeleníti őket (nincs üres vagy nem működő gomb).

### Forráskódból indítás
1. Klónozd vagy töltsd le a repót, és másold mellé a `pets/` mappát a Release ZIP-ből.
2. Telepítsd a Pillow-t (ha még nincs meg):
   ```powershell
   py -3 -m pip install pillow
   ```
3. Indítás: dupla klikk a `run.bat`-ra, vagy `pyw -3 app.py` / `pythonw app.py`.

Egy példány futhat egyszerre (named mutex).
- **Kilépés:** tálcaikon jobb klikk → *Kilépés*.
- **Megjelenít / elrejt:** `Ctrl+Alt+C` (a panelen átállítható), vagy dupla klikk a tálcaikonon.
- **Beállítások:** bal klikk a tálcaikonon (vagy jobb klikk → *Beállítások…*).

## Mit tud

- **8 irányú macska**, minden animáció mind a 8 nézetben.
- **Rugalmas követés:** séta és futás hiszterézissel, 60–240+ Hz monitorfrissítéshez igazított ütemezés.
- **Rejtett rendszerkurzor (alapból):** a macska áll a kurzor helyén, kattintáskor felvillanó vagy állandó jelölővel.
- **Kattintás / hosszú nyomás:** bal klikk → bal mancs, jobb → jobb mancs, középső → mindkét mancs.
- **Húzásmód választható:**
  - *Nyújtózkodás* (`stretch`): a macska a kurzorhoz ragadva nyújtózik.
  - *Üljön és várjon* (`sit`): szövegkijelöléskor helyben marad, a kurzor felé fordul, elengedéskor utánad megy.
- **Görgetés:** a görgő tempójával előre/hátra bukfencezik (`roll`), egész fordulatnál áll meg.
- **Simogatás & körözés:** gyengéd oda-vissza mozgatás a macskán → `purr_and_turn` (szívecskékkel); ~2 kör a macska körül vagy gyors rázás → `spin_and_fall` (keringő csillagokkal).
- **Pihenés & alvás:** 1 mp után leül, 2,2 mp után lefekszik, majd alszik (`Zzz`). Hosszú alvás után ébredéskor nyávog egyet.
- **Sarokban pihenés:** követés helyett a választott sarokban marad (*Bal fent / Jobb fent / Bal lent / Jobb lent*), a rendszerkurzor ilyenkor látható marad.
- **Elrejtés képernyőképről / képernyőmegosztásról** (`WDA_EXCLUDEFROMCAPTURE`, Windows 10/11).
- **Jelölők:** Mancs, Pont, Nyíl (a rendszerkurzorból futásidőben kinyerve), Lézer, Gombolyag, Halacska.
- **Indulás a Windows-zal**, választható gyorsbillentyű, többmonitoros DPI támogatás.

## Felépítés

| fájl / mappa | mi ez |
|---|---|
| `app.py` | vékony belépési pont és kompatibilitási re-export shim |
| `macskattinto/config.py` | útvonalak, alapértelmezések, atomikus `config.json` mentés (`APPDATA` fallbackkel), autostart |
| `macskattinto/win32.py` | Win32 `ctypes` kötés, DPI/monitor, kurzor-rejtés és -kinyerés, `LayeredWindow` |
| `macskattinto/sprites.py` | sprite-csíkok, LRU cache-ek, játék-jelölők (`laser`/`yarn`/`fish`), `Marker` |
| `macskattinto/brain.py` | `Press` dataclass és `Brain` állapotgép (követés, kattintás, húzás, görgetés, simogatás, körözés, alvás) |
| `macskattinto/effects.py` | csomag-független effektek (`Zzz`, szívecske, csillag) |
| `macskattinto/panel.py` | grafikus beállítás-panel (Pillow réteg-ablak) |
| `macskattinto/app.py` | `App` osztály, lockolt ticker-szál, tálcamenü, hook, leállítás |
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
- **CC BY 4.0 kisállat-csomag (Release ZIP):**
  - *Toon Cat FREE* by [Omabuarts Studio](https://sketchfab.com/omabuarts) ([Sketchfab](https://sketchfab.com/3d-models/toon-cat-free-b2bd1ee7858444bda366110a2d960386))
  - Licenc: [Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)
  - Az 5 bunda-változat (Vörös, Tarka, Sziámi, Szmoking, Ezüst) analitikus Blender shaderrel és procedurális rig-animációkkal készült ebből a modellből.
- **Inspiráció:** [Bitan Paul – Cat Cursor](https://www.catcursor.space/) és [PawCursor](https://github.com/miniongk/PawCursor).
- **Harmadik felek:** Python (PSF), Pillow (HPND).
