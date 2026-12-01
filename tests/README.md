# Teton Atlas test suite (for build sessions)

Headless Chrome (Python Playwright) against the real app, with GitHub, Overpass and the map libraries mocked.
Nothing here talks to the live data repo or the live site.

## Setup in a fresh session (paths are fixed on purpose)
```bash
cd /home/claude
git clone https://github.com/mackayoakey/teton-atlas.git          # the app (push access attached via add_repo)
git clone https://github.com/mackayoakey/teton-atlas-data.git     # READ ONLY: test fixture (data/atlas.json, history.json). Never push to it.
cp -r teton-atlas/tests /home/claude/test
mkdir -p /home/claude/libs && cd /home/claude/libs && npm i maplibre-gl@4.7.1 maplibre-contour@0.1.1 pmtiles@3.2.1   # unpkg.com is blocked in build sessions
pip install --break-system-packages playwright    # Chrome is at /usr/bin/google-chrome
```
Owner/guest PIN checks in `v28.py` read `TETON_OWNER_PIN` and `TETON_GUEST_PIN` from the environment (the PINs are not written in this public repo; ask the user, or skip those checks).

## Run
Run from the app folder (the mock web server serves the current directory on 127.0.0.1:8766). One suite at a time (they share the port).
```bash
cd /home/claude/teton-atlas
for t in v23 v22 v213 v212 v211 v21 v28 v27 two race_diag; do timeout 500 python3 -u /home/claude/test/$t.py > /tmp/r_$t.log 2>&1; grep -E "^FAIL|passed" /tmp/r_$t.log | tail -4; done
```
Each suite takes 1–6 minutes; run long batches in the background and poll the logs.

## Files
- `mock.py`: static server + in-memory GitHub repo mock (contents API, blobs, 409 on stale sha).
- `two_helpers.py`: loads the fixture atlas, `check()`, `sync()`, `ev()`.
- `tlib.py`: `dev(browser, w, h, cfg, name)` = a page seeded with the fixture, a 7-day login, routed libraries, mocked GitHub and Overpass. `phone(b)` = 393×852.
- `vNN.py`: one suite per version (what that version added), `two.py` + `race_diag.py`: sync merge and setup diagnosis.

## Traps that cost time before
- Seed `teton-auth-v1` or the PIN screen hides everything (tlib does this).
- One invalid map layer filter rejects the whole style: always check `map.getLayer('o-bg')` exists.
- `page.evaluate` waits for a returned Promise: end with `; 0` when calling something that awaits a dialog.
- Don't call one page from inside another page's exposed function (deadlock).
- Overpass "OK" answers can carry a timeout remark; the mock can send one (`REMARK_NEXT`).
- Elevation tiles and OpenFreeMap tiles are blocked: charts use stored elevations; screenshots have a blank base map.
