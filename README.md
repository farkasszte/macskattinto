# Macskattintó – asztali macska-kurzor

Egy kis Windows-os program: a macska az egérmutató helyén jelenik meg, követi a kurzort,
kattintásra mancsot üt, húzásra nyújtózkodik, görgetésre gurul, pihenésre leül és elalszik.
Saját implementáció (Python 3 + Pillow + Win32 `ctypes`), a catcursor.space ötlete alapján.

## Indítás

- Dupla klikk a `run.bat`-ra, vagy
- `pyw -3 app.py` (ha a `py` launcher van a gépen), vagy
- `pythonw app.py`

A program a `pets/` mappából tölti a kisállatokat (lásd lent); ha üres, üzenődoboz jelzi.
Egy példány futhat (named mutex): egy második indítás csendben kilép.

**Kilépés:** tálcaikon (kis macska) jobb klikk → *Kilépés*. (Windows 11-en a
tálcaikon a rejtett ikonok között, a `^` alatt lehet.)
**Megjelenít / elrejt:** `Ctrl+Alt+C` (a panelen átállítható), vagy dupla klikk a tálcaikonon.
**Beállítások:** bal klikk a tálcaikonon (vagy jobb klikk → *Beállítások…*) – grafikus panel nyílik.

## Mit tud

- **8 irányú macska:** a mozgás irányába fordul (jobbra, jobbra-le, le, balra-le,
  balra, balra-fel, fel, jobbra-fel), minden animáció mind a 8 nézetben megvan.
- **Szorosan követi a kurzort:** rugalmas követés (sebesség = távolság × 24,
  460–2900 px/s), 0,1–0,3 mp alatt beéri; sétál, illetve futó animációt vált.
- **A nyíl kurzor el van rejtve** (alapból): helyette a macska áll a kurzor helyén,
  és a jelölő (alapból mancslenyomat) csak kattintáskor villan fel (felpattan, majd
  0,5 mp alatt elhalványul) — vagy a „Jelölő” menüben állandóra állítható.
- Kattintásra mancsot üt: bal klikk → bal mancs, jobb klikk → jobb mancs,
  középső klikk → mindkét mancs. A pacsi a gomb felengedésekor jön (gyors kattintás),
  vagy 0,48 mp nyomvatartás után; ha közben elmozdítod az egeret, az már húzás.
- **Húzásra** (nyomva tartott gombbal mozgás) a macska a kurzorhoz ragad és nyújtózik
  (`stretch`, gyorsított, ismétlődő animáció), amíg húzod; elengedésre visszatér a
  szokásos követéshez.
- **Görgetésre** a scroll tempójával gurul (`roll`): fordulatonként pörög, a görgetés
  irányával egyezően (ellentétes görgetésre visszafelé), és a következő egész
  fordulatnál áll meg, amikor abbahagyod.
- **Kisállat választható:** a `pets/` mappa csomagjai közül (alapból fekete, vörös és
  szürke macska) — *Beállítások → Kisállat*. A választás a config `pet` kulcsa; a
  mancsjelölő a választott kisállat színében jelenik meg.
- **Jelölő választható:** mancslenyomat (26 px), pont vagy a rendszer hagyományos
  nyílkurzora (futásidőben a gép saját kurzorából kinyerve, a hegye a kurzoron);
  emellett állítható, hogy mindig a kurzornál látszódjék vagy csak kattintáskor.
- **Indulás a Windows-zal** (bejelentkezéskor, `HKCU\…\Run` → „Macskattintó”) és
  **gyorsbillentyű** (Ctrl+Alt+C / Alt+Shift+C / Ctrl+Alt+Shift+C / Nincs).
- **Induláskori `loading` animáció:** a macska az első egérmozdulatig gyúr (vagy a
  clip végéig, 3,2 mp-ig), utána áll be a szokásos viselkedésre.
- **Mindig felül:** a macska a topmost z-sáv tetején van (a saját beállító-panel fölött is);
  0,1 mp-enként oda is emeljük (`SetWindowPos(HWND_TOPMOST, SWP_NOACTIVATE)`).
- Ha a kurzor nem mozdul: 1 mp után leül, 2,2 mp után lefekszik (2,1 mp animáció),
  majd elalszik (Zzz). Bármi mozdulásra felkel (pár tized mp), és megy utána.
- Ha gyorsan rázza az egeret: megszédül és eldől.

## Tálca menü és beállítás-panel

A tálcaikon jobb klikkje rövid menü: **Beállítások…**, **Macska megjelenítése** (be/ki), **Kilépés**.
A bal klikk a beállítás-panelt nyitja/zárja. A panel nem záródik be minden kattintásra, mint a
natív menü: a beállítás azonnal életbe lép és a panel újrarajzolódik; zárja a **×**, a panelen
kívüli kattintás, vagy a tálcaikon újbóli klikkje.

A panelen (kártyák):

- **Macska:** Megjelenítése, Rendszerkurzor elrejtése (bekapcsolva a nyílkurzor láthatatlan,
  helyette a macska van a kurzor helyén; ha be van kapcsolva és a program összeomlik, a
  `Ctrl+Alt+Del` / kijelentkezés visszaállítja a kurzort)
- **Jelölő:** Mancslenyomat / Pont / Nyílkurzor; Mindig / Kattintáskor (az állandó jelölő csak
  rejtett nyílnál látszik)
- **Megjelenés:** Méret 75% / 100% / 125% / 150%; Kisállat (a `pets/` csomagjai)
- **Rendszer:** Indulás a Windows-zal; Gyorsbillentyű: Ctrl+Alt+C / Alt+Shift+C /
  Ctrl+Alt+Shift+C / Nincs (megjelenít/elrejt)
- **Kilépés** gomb

A beállítások a `config.json`-ba mentődnek: ha van a program mellett, oda; különben
`%APPDATA%\Macskattinto\config.json`-ba (Program Files alatt a program mellé nem lehet írni).
A láthatóság is mentődik: rejtve bezárva rejtve indul.

## Kisállat-csomag (pet pack)

A program csak a *motort* tartalmazza; a kisállatokat a `pets/<id>/` mappák adják:

```
pets/<id>/pack.json            név, szín, geometria, animáció-idők, hotspotok
pets/<id>/<irány>/<anim>.webp  1 sor, frames × 174×194 px (2x), veszteségmentes WebP
pets/<id>/paw.png              a csomag mancsjelölője (opcionális; különben assets/paw.png)
```

`pack.json`:

```json
{
  "name": "Fekete macska",
  "order": 0,
  "swatch": [28, 28, 30],
  "dirs": ["right", "down_right", "down", "down_left", "left", "up_left", "up", "up_right"],
  "cell": [174, 194],
  "pivot": [87, 172],
  "hotspot": {"right": [110, 164], "...": [0, 0]},
  "animations": {"idle": {"frames": 16, "duration_ms": 4000, "loop": true}, "...": {}},
  "paw": "paw.png"
}
```

- `hotspot`: irányonként az a pont a cellában (2x pixelben), ami a kurzoron áll (a mancs talpa);
  hiányzó irányra a `pivot` érvényes.
- A kód által használt animációk: `loading`, `idle`, `walk`, `run`, `sit`, `lie_down`, `sleep`,
  `wake_up`, `left_paw`, `right_paw`, `both_paws`, `spin_and_fall`, `stretch`, `roll`
  (`meow`, `purr_and_turn` a készletben lehet, a viselkedés nem használja).
- Új csomag: tedd a mappát a `pets/` alá, indítsd újra a programot — a panel „Kisállat”
  sorában megjelenik. A `build_atlas.py` a saját (`research/dirs*`) csíkjaidból épít csomagot.

## Fájlok

| fájl | mi ez |
|---|---|
| `app.py` | a program (Win32 rétegablak + egér-hook + állapotgép + panel) |
| `pets/` | kisállat-csomagok (nincs a nyilvános repóban, lásd lent) |
| `assets/dot.png`, `assets/paw.png` | jelölők: pont, mancs-tartalék (saját rajz) |
| `assets/arrow.png` | tartalék nyíl (alapból futásidőben a rendszer kurzorából) |
| `assets/cat.ico` | tálcaikon (az első csomagból készül) |
| `build_atlas.py` | a csomagok építése a `research/dirs*` csíkokból (`python build_atlas.py`) |
| `research/` | nyers csíkok (`dirs`, `dirs_orange`) és tesztek (`sim.py`, `behavior_test.py`, `live_test.py`) |
| `tools/blender_cat/` | saját, Blenderben scriptből épített 3D macska (a csontvázhoz CC0 GLB) – lásd a mappán belüli README-t |
| `LICENSE`, `.gitignore` | MIT licenc a kódra; a kizárt fájlok (`pets/`, `research/dirs*`, `config.json`, …) |

## Hogyan működik

- A macska egy átlátszó (per-pixel alpha), kattintás-átengedő, mindig felül lévő
  Win32 ablakban jelenik meg (`UpdateLayeredWindow`), így nem zavarja az egeret.
- Az egérpozíciót `GetCursorPos` adja; a kattintást, a görgetést és a gomb-felengedést
  egy alacsony szintű egér-hook (`WH_MOUSE_LL`) figyeli, de nem nyeli el az eseményt.
  Elveszett „up” esetén az OS gombállapota (GetAsyncKeyState) javítja a húzás állapotát.
- Az irányt a kurzor mozgásvektora adja (simítva, 30 fokos hiszterézissel).
- A csíkokat igény szerint tölti be (LRU cache: 4 csík + 128 kész frame + 64 jelölő-frame;
  a program memóriája így ~30–45 MB).
- A nyílkurzor jelölő futásidőben a gép aktuális nyilából készül (`LoadCursorW(IDC_ARROW)`,
  rejtett kurzornál `%SystemRoot%\Cursors\aero_arrow.cur`); így nem kell kurzor-bitmapet
  terjeszteni.
- A szürke macska a vörösből készül (`build_atlas.py`, szaturáció 0,12).

## Licenc és terjesztés

- **A kód** MIT licencű (`LICENSE`).
- **A kisállat-készletek nem részei a nyilvános csomagnak.** A `pets/` és a
  `research/dirs`, `research/dirs_orange` (kinyert csíkok) a `.gitignore`-ban vannak;
  a demóból kinyert macska-grafika a szerző (catcursor.space) műve, csak személyes
  használatra való — terjesztéshez, publikáláshoz engedély vagy saját/nyílt licencű
  grafika kell (a formátum ehhez adott: lásd *Kisállat-csomag*).
- **Harmadik felek:** Python (PSF licenc), Pillow (HPND licenc).
- **Név:** a „Macskattintó” a projekt saját neve; ne használd a „Cat cursor” nevet vagy a
  demó képeit/szövegeit.
