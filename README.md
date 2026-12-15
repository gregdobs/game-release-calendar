# Game Release Calendar

A single-file, offline-capable calendar of video game releases for 2025–2027.
Open **`index.html`** by double-clicking it. No server, no install, no build step.

1,835 titles: 731 from 2025, 840 from 2026 (717 dated) and 264 from 2027
(52 dated so far). The **/26** badge next to the logo is the year picker. It
opens on the current year and remembers your choice. Month arrows run on into
the neighbouring year, search and the watchlist cover every year, and a past
year's *Up next* becomes a "year in review".

---

## Using it

| | |
|---|---|
| **Opens on the current month** | Today's cell is ringed in green and badged `TODAY`; past days are dimmed. |
| **Up next strip** | The six highest-profile upcoming releases. Click one to jump to its month. |
| **Platform chips** | PC · PlayStation · Xbox · Nintendo · Mobile · VR. Click to combine; click again to clear. |
| **Hover a game** | Detail card appears — art, exact date, countdown, platforms, Metascore, Steam price. |
| **Click a game** | Pins the card so you can reach the store buttons. `Esc` or click away closes it. |
| **Search** | Searches all 875 titles across the whole year and swaps the grid for a result list. |
| **Undated & 2027** | Collapsible shelf at the bottom for announced-but-undated titles. |
| **Ranking** | Switch between editorial hype scores and live RAWG data (see below). |

Games within each day are ordered **most-anticipated first**. A left edge in
amber marks a major release, blue a notable one.

### Storefront links

Every card links to Steam, PS Store, Nintendo, Xbox, Amazon, and the Game
Informer page — but only for platforms that game actually ships on. Steam links
go to the **exact verified app page** for the 543 titles matched to a real Steam
listing; everything else opens a pre-filled search.

---

## Ranking: how "expected popularity" is computed

Ships with a **curated hype score** (0–100) blending three signals:

1. A franchise/publisher prior for ~160 known franchises (`hype.py`), matched
   on whole words, so "Stray" doesn't hit "Astray"
2. Platform reach — simultaneous multi-platform launches signal a bigger push
3. Critic reception — OpenCritic (60%) and Metacritic (40%), whichever exist

A franchise prior describes a franchise's *new* game. Ports and re-releases
(title markers like *Remastered* / *Edition* / *Collection*, a Steam page dated
before 2026, or the `KNOWN_RERELEASES` list), later platform launches of the same
title, spin-offs (*Monopoly: Star Wars*) and mobile-only entries are pulled back
toward the 40-point baseline. The detail card says when that happened.

### OpenCritic scores

OpenCritic's only official API is on RapidAPI (`api.opencritic.com` itself
rejects direct calls). Subscribe to the free tier of
<https://rapidapi.com/opencritic-opencritic-default/api/opencritic-api>, then:

```bash
setx OPENCRITIC_API_KEY "your-rapidapi-key"
python opencritic.py
python build_data.py
```

The free plan allows 25 searches and 200 requests a day; the script stays
under both (`--searches N` / `--limit N` lower the caps for a second run the
same day). Titles pinned by OpenCritic id in `opencritic_manual.json` skip the
search, so the top ~30 cost one request each. Sequel numbers must agree when
matching, so *Slay the Spire 2* never takes *Slay the Spire*'s score.

Only released titles are queried, highest-ranked first; results cache in
`opencritic_cache.json` and no-review titles are re-checked weekly. A 429 stops
the run with progress saved. Without a key, put scores in
`opencritic_manual.json` (format in `opencritic.py`). Scores feed the ranking,
the **OpenCritic score** filter and the detail card.

### Cover art for games without a Steam page

Console exclusives (God of War Laufey, Mario Kart World…) have no Steam art, so
`wiki_art.py` takes the cover from the game's English Wikipedia infobox — public
API, no key. It matches the exact title first, then searches; an article only
counts if it has an `{{Infobox video game}}` whose release years fit (so a 2026
remake never gets the 1998 box). Results cache in `wiki_art.json`; misses are
retried every 14 days, since upcoming games get articles late.

```bash
python wiki_art.py        # or: python build_data.py --art
python build_data.py
```

Wikipedia throttles anonymous clients, so the script paces itself at one
request every 3 seconds; a first full pass over ~460 titles takes 20–30 minutes,
later runs only check new or missed titles. Covers are mostly fair-use images
hotlinked from `upload.wikimedia.org`; the detail card credits and links the
article. They're shown uncropped on a blurred copy, since box art is portrait.

### Switching to live RAWG data

Click **Ranking** in the toolbar. No Python, no rebuild.

1. Register at <https://rawg.io/apidocs> — free, no card.
2. Copy the key from your RAWG profile page.
3. Paste it into the panel and press **Save & test**. It validates against RAWG
   immediately and tells you if the key is wrong.
4. Press **Fetch live ranking**. About a minute for all 875 titles, with a
   progress bar; it's resumable and safe to interrupt.

Scores switch to RAWG's `added` metric (how many users track the game),
log-normalised to 0–100. The dot on the Ranking button turns green, cards gain a
**RAWG tracking** figure, and anything RAWG can't match keeps its editorial
score. **Editorial** reverts (the cache is kept, so switching back is
instant); **Clear** wipes key and cache.

The key is stored in `localStorage` only — never written into `index.html`, so
rebuilding or sharing the file cannot leak it. Results cache locally, so you pay
the fetch once and reloads are instant.

> RAWG's free tier is 20,000 requests/month. A full pass costs ~875, so roughly
> 22 full refreshes per month.

**Build-time alternative.** To bake ranking into `index.html` for everyone —
e.g. sending the file to someone who has no key — set the key and rebuild:
>
> ```bash
> setx RAWG_API_KEY "your-key-here"
> python build_data.py
> ```

#### Why errors say what they say

RAWG returns CORS headers on success but **not** on error responses. A browser
therefore can't read a `401` at all — a rejected key surfaces as an opaque
"Failed to fetch", indistinguishable from being offline. The page resolves this
by probing RAWG's keyless root endpoint: if that answers, the key is bad; if it
doesn't, the connection is. During a bulk fetch, 8 consecutive failures abort the
run rather than burn quota.

---

## Refreshing the data

```bash
python build_data.py --refresh
```

One command updates everything except Wikipedia covers:

1. re-downloads and re-parses the Game Informer schedule for every year in
   `schedule.YEARS`;
2. `steam.py` matches new titles on Steam and retries earlier misses
   (upcoming games often get a store page late);
3. `steam_details.py` fetches details for new apps and re-fetches any that
   were still "coming soon" (their dates, art and blurbs change near launch);
4. checks OpenCritic if `OPENCRITIC_API_KEY` is set (25 searches a day);
5. regenerates `index.html`.

Expect 10–15 minutes, mostly Steam's rate limit. Add `--art` to also look up
missing Wikipedia covers (slow, so it is opt-in). Without `--refresh` the
build just uses the local caches (seconds). To add a year, append it to
`YEARS` in `schedule.py` and run with `--refresh`. Commit and push afterwards
to publish.

---

## Date verification

Game Informer is the primary schedule; every high-profile date was
cross-checked against Steam's own `release_date`. Re-run with
`python verify_dates.py` (writes `verify_report.txt`).

Result for the top 45 titles: **25 exact matches, 19 off by exactly one day, 1 outlier.**

- The one-day gaps are a **systematic timezone artifact, not disagreement** —
  Steam was earlier in all 19 cases and later in zero, because Steam renders
  dates in store-local time while Game Informer lists the nominal launch day.
- The single outlier is **Enshrouded**: Steam reports Jan 24 2024 (its Early
  Access launch) where Game Informer lists Oct 15 2026 (the 1.0 / PS5 release).
  Both are correct about different events.

Game Informer's date is used as canonical throughout.

### A note on apparent duplicates

Some titles appear on two or three different dates. These are **not duplicates** —
they are staggered per-platform launches, and every repeated entry has a
disjoint platform set. Forza Horizon 6 is Xbox/PC on May 19 with PS5 still TBA;
The Relic: First Guardian lands on PS5/PC, Xbox, and Switch 2 on three separate
dates. Cards for these titles carry an **"Other platform dates"** panel listing
the sibling releases. 88 titles are cross-linked this way.

---

## Files

| File | Purpose |
|---|---|
| `index.html` | **The deliverable.** Self-contained; data inlined. |
| `app_template.html` | UI source. Edit this, then rebuild — never edit `index.html` directly. |
| `build_data.py` | Merges sources, scores, writes `index.html`. |
| `schedule.py` | Years covered, and the combined per-year schedule loader. |
| `parse_gi.py` | Parses one year's Game Informer schedule (`python parse_gi.py 2027`). |
| `steam.py` | Resolves Steam app IDs, Metascores, prices, capsule art. |
| `hype.py` | Curated franchise weighting, port/spin-off damping, critic blend. |
| `opencritic.py` | OpenCritic review scores via RapidAPI (cached, resumable). |
| `steam_details.py` | Optional richer pass: full-size art, genres, blurbs. |
| `verify_dates.py` | Cross-checks dates against Steam. |
| `gi<year>.html`, `*_cache.json`, `gi_parsed_<year>.json` | Cached source data. |

> Edit `app_template.html`, not `index.html` — the latter is regenerated on
> every build and your changes would be overwritten.

### Genres and blurbs

1,128 of the 1,136 Steam-matched titles carry genre tags, a short description,
full-size 460×215 header art and Steam's own release date (used to spot ports),
from `steam_details.py`. That endpoint is rate-limited (~1s per app), so a
pass over a new year takes several minutes. Cards without details simply omit
those fields.

To fetch details for newly matched titles (resumable, safe to interrupt):

```bash
python steam_details.py
python build_data.py
```

## Known limits

- Art and images load from Steam's CDN, so cards show placeholders offline.
  Everything else works with no connection.
- 59 PC titles have no Steam page yet (Crimson Desert, Hytale, WoW: Midnight and
  other non-Steam releases); those fall back to a Steam search link.
- Amazon has no public catalogue API, so Amazon links are always searches.
- Late-2026 months are sparse (Nov: 14, Dec: 6) because publishers haven't
  announced those dates yet — re-run `--refresh` periodically.
