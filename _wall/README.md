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

## How it corrects itself (`autotune` in sources.yml)

| When | It does |
|---|---|
| One outlet is more than 20% of the week's items | Down-weights it until it's back under |
| One person is on more than 2 items in a day | Skips the rest of their items that day |
| One person is in more than 10% of the week's items | Down-weights them until they're back under |
| A section is under quota 3 days running | Adds a search for that section for 14 days: today's best-matching news-tab term, or else its fixed fallback |
| A source fails 5 runs in a row | Switches it off and lists it in `needs_attention` |
| A term spikes against its 30-day average, or a trending search matches a section | Follows it with a search for 7 days |
| More than 15% of what it fetches is repeats | Fetches more sources and wildcards until repeats drop |
| A new billionaire/founder/CEO name appears in 3 outlets within 14 days | Adds them to the oligarch list at tier 4 |

The "news tab" is Google News's own sections plus Google Trends' trending searches.
Each section builds a vocabulary from its recent headlines; a news-tab term belongs
to the section whose words its headlines share most, and unrelated news (sports,
weather) matches nothing and is ignored.

Every change is logged in `state.json` (`changes`) and summed up in a GitHub issue
each Monday, along with how varied the wall was: outlets, a diversity score (1 = even),
repeat rate, new outlets, and each oligarch's draws against what the sampler expected.
Close the issue if it looks fine; comment with anything to undo.

## What the page gets

`feed.json` holds the last 7 days of items, each with its age in days as the last
field. The page shuffles them and goes through every one before repeating;
today's items go in twice, so they come up more often.

## Running it locally

    pip install -r _wall/requirements.txt
    python _wall/wall.py --state /tmp/state.json --out /tmp/feed.json
    python -m pytest -q _wall/tests

## The portal page

Source is in `portal/`. `portal/build.sh` rebuilds the site's `index.html`.
