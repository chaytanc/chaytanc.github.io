# The homepage wall

What flies past the portal door on the homepage. A daily GitHub Action
(`.github/workflows/wall-feed.yml`) runs `wall.py`, which writes `feed.json` and
`state.json` to the `wall-data` branch. The homepage loads `feed.json` from there,
and falls back to the snapshot built into the page if it can't.

## Editing what it watches

- `sources.yml` — sections, their quotas, their feeds, the watched people, wildcards.
- `oligarchs.json` — the people sampled each day: tier, AI flag, match terms. Tiers,
  weights and the AI multiplier are in `_about`.

## Lists that grow on their own (in `state.json` on `wall-data`)

- `watched_auto` — people quoted often in headlines ("X says …"). Their quotes count
  as theirs from then on; they drop off after 30 quiet days. Move anyone worth keeping
  into `watched_people`.
- `candidates` — names that appear as "billionaire …", "founder …" or "CEO …" and
  aren't in `oligarchs.json`. Review only; add the ones you want.
- `failed` — sources that didn't load on the last run.

## Running it locally

    pip install -r _wall/requirements.txt
    python _wall/wall.py --state /tmp/state.json --out /tmp/feed.json
    python -m pytest -q _wall/tests

## The portal page

Source is in `portal/`. `portal/build.sh` rebuilds the site's `index.html`.
