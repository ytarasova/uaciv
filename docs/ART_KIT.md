# The art kit

The map's art is drawn in code. The art kit lets new wonders, resources, animals, Great People and culture entries
get art in the map's style from data, instead of a hand-written painter for each.

| Module | What it does |
| --- | --- |
| `web/js/render/art/kit.js` | Parts (onion dome, drum, cupola, dome, roofs, towers, walls, colonnades, castle walls, keeps, statues, trees, rocks, water, grass, horses …), the palette, and the painter that applies the outline, shadow and highlight |
| `web/data/motifs.json` | Wonder motifs as lists of parts, shared by every edition ([format](DATA_CONTRACTS.md#motifsjson-shared-not-per-edition)) |
| `web/js/render/art/kit-icons.js` | Icons for data rows: `iconFor(kind, id)`, `drawKitIcon`, `kitIconSVG` |
| `web/js/render/art/skyline.js` | City skylines from OSM building tags: `skylineFromBuildings(tags)` |
| `web/dev/kit.html` | Every part, motif and icon, at the sizes the map uses |

All art is original. Never copy or trace art from the Civilization games, an icon set or a photo.

## See the kit

```sh
uv run python -m pipeline serve
# open http://127.0.0.1:8765/dev/kit.html
```

Edit a part, a motif or an icon, then press **Reload art**. Each motif is shown on map hexes at the four zoom tiers
beside its neighbours, and on its own with a link to its reference photo and the result of the lint.

## Add a wonder motif

1. Find a reference: a photo or print on Wikimedia Commons that is CC0 or public domain. Look at it for the shapes that
   say what the place is (a tall tower with a cone roof, gold domes, a cliff with caves). Do not trace it.
2. Add an entry to `web/data/motifs.json`: an id, a `label`, a `kind`, the `ref`, and the `parts` from back to front.
   Start from a motif that looks similar.
3. Name the id in the wonder's `motif` field in its edition's `wonders.json`.
4. Open the kit page. Check the motif at the far zoom: if it is busy, mark small details with `"min": "mid"` or
   `"min": "near"`.
5. Run the tests: `uv run python -m unittest discover -s tests`. `tests/js/kit.test.mjs` fails when a part is unknown,
   a colour is not a palette role, a shape leaves the box or a zoom tier has too many parts.

The 22 motifs in the library are:

| Id | Drawn from |
| --- | --- |
| `domes`, `tserkva`, `ruins` | the earlier hand-painted motifs, re-expressed as parts |
| `castle_rock` | Kamianets-Podilskyi Castle |
| `fortress_river` | Khotyn Fortress |
| `castle_brick` | Lubart's Castle, Lutsk |
| `baroque_church` | St Andrew's Church, Kyiv |
| `opera` | Lviv Opera House |
| `constructivist` | Derzhprom, Kharkiv |
| `stairs` | Potemkin Stairs, Odesa |
| `column_statue` | Independence Monument, Kyiv |
| `khan_palace` | Khan's Palace, Bakhchysarai |
| `observatory` | Pip Ivan, Chornohora |
| `cossack_fort` | the Zaporozhian Sich |
| `stone_hill` | Kamiana Mohyla and its stone idols |
| `steppe_horses` | Przewalski's horses at Askania-Nova |
| `delta` | Vylkove, Danube Delta |
| `landscape_park` | Sofiyivka Park, Uman |
| `university_red` | the Red Building of Kyiv University |
| `monastery` | Pochaiv Lavra |
| `cave_town` | Chufut-Kale |
| `steppe` | Khomutovskyi Steppe, Ukrainian Steppe Nature Reserve |

The ids name what a motif shows, not one place, so other wonders can use them.

## Add a part

A part in `PARTS` (`kit.js`) has a label, default parameters and `shapes(params, tier)`. It returns shapes that name
palette roles. The kit fills them, washes them with shadow and light (`shade: "box"` or `"round"`) and outlines them.
Use `tier` (0 far … 3 close) to leave out windows, courses and other fine detail on small sprites.

## Add an icon

Add an entry to `ICONS` in `kit-icons.js` under its kind (`resource`, `animal`, `person`, `culture`): a label and
shapes in a 24 × 24 box, with the ground near y = 22. Keep the silhouette bold: it must read at 16 px. Add the id
to the list in `tests/js/kit.test.mjs`. Draw it in HTML with `kitIconSVG(kind, id, {size, title})` and on a canvas
with `drawKitIcon(ctx, kind, id, x, y, size)`.

## City skylines from OSM

`skylineFromBuildings(buildings)` takes the tags of a city hex's buildings (`building`, `building:levels`, `height`,
`roof:shape`, `roof:colour`, `building:colour`, `amenity`, `denomination`) and returns kit parts:

- onion roofs, and Orthodox or Greek Catholic churches, give onion domes in the roof's colour;
- other churches give a tower with a spire; `roof:shape=dome` gives a dome;
- buildings of 9 or more levels, or 30 m and taller, give modern blocks; industrial buildings get a chimney;
- the rest are walls with windows, under a pitched roof when the roof is pitched.

Churches and domes are chosen first, then the tallest buildings, up to 7 buildings and 12 parts. Draw the result with
`drawParts(ctx, key, parts, x, y, size)`. The map does not use it yet: a later change will feed it each city's
buildings from the OSM extract the roads pipeline downloads.

## Release notes

- **Black stork, moose, great bustard and common crane** (`iconFor("animal", id)`: `black_stork`, `moose`, `bustard`,
  `crane`), for the Ukraine edition's signature animals (the `stork` icon is the white stork).

- **Steppe** (feather grass and a kurgan with a stone idol), for the steppe nature reserves of the Ukraine
  edition's wonders.

- **Art kit.** Wonder motifs are now data: 31 parametric parts drawn in the map's style, and a shared motif library
  (`web/data/motifs.json`) that any edition can name.
- **18 new Ukrainian motifs**, each drawn from a CC0 or public-domain reference photo, ready for the next wonders.
- **Onion domes, the wooden church and the ruins** are now drawn by the kit, with the same layout and more detail at
  close zoom (log courses, fluting, arched windows, a broken column).
- **42 icons** for the coming resources, animals, Great People classes and culture entries.
- **Skylines from OSM tags**, a converter for city tiles that a later change will wire to the map.
- **Kit page** at `/dev/kit.html` for artists.
