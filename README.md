# CrewPark data

CrewPark's own data: lots outside Toronto, studios and filming areas. It lives on GitHub so it can change **without a Netlify deploy**.

Everything else is open data that other projects keep up to date. It's collected here when the files are built, and never stored in this repo.

GitHub rebuilds it every morning and whenever `main` changes, checks it, and serves it at `https://dfgfx.github.io/crewpark-data/`. The app asks for `manifest.json` when it opens and downloads only the files that changed.

**This repo is public.** Never put crew notes, names, shows or anything private in it.

| Path | What it is |
|---|---|
| `lots/gtha.json` | Lots outside Toronto, kept by hand, one per line |
| `lots/spots.json` | Studios and filming areas |
| branch `rules` | Our own weekly rebuild of the street rules ("Rebuild street rules"). The daily update uses it when it's newer than ParkFreeTO's |
| `tickets/tickets.json` | Toronto tickets counted by block and hour, made each month on GitHub from the City's files. Don't edit it |
| `tools/` | Builds the files, stops a bad update, and warns if the street rules get old |
| `.github/workflows/update.yml` | Does it all on GitHub |

Toronto and GTA street rules, address search, Green P rates and other Toronto lots come from [ParkFreeTO](https://github.com/abedinio/parkfree-to). The app reads road closures and the street map straight from their sources, not from here.

## Changing a lot

Edit its line in `lots/gtha.json` on GitHub, press Commit, and it's live in a few minutes.

| Field | Meaning |
|---|---|
| `id`, `city`, `n`, `addr`, `ll` | A name that never changes, the city, what people see, the address, `[longitude, latitude]` |
| `form` | `surface`, `garage` or `underground` |
| `ht`, `cap` | Clearance in metres, number of spaces. Leave out if unknown |
| `free: 1` | Free |
| `pay` | When it charges: `d` days, `s` and `e` start and end in minutes after midnight, `hr` dollars an hour, `max` the most for that window, or `nomax: 1` if there's none. `first` free minutes, `lim` longest stay in that window, `hol: 1` if holidays pay too |
| `hr` | The hourly rate when the daily maximum isn't known. The app won't guess a total |
| `mx` | Longest stay, in minutes |
| `no` | Closed or not allowed, same windows as `pay` |
| `via: "listing"` | The price came from another site, not the city. The app shows it as rough |
| `url`, `seen` | Where it came from, and when |

Days add up: Monday 1, Tuesday 2, Wednesday 4, Thursday 8, Friday 16, Saturday 32, Sunday 64. Weekdays are 31, every day is 127. 9 am is 540, 6 pm is 1080.

## Setting it up once

1. In this repo's **Settings, Pages**, set Source to **GitHub Actions**.
2. In **Actions**, open "Update CrewPark data" and press **Run workflow**.

## Trying a change on a computer

```sh
git clone --depth 1 https://github.com/abedinio/parkfree-to ../parkfree-to
python3 -I tools/build.py ../parkfree-to/web/data site
python3 -I tools/check.py site
```

## Being a good guest

Everything here comes from other people's servers, so we ask for as little as we can.

- Phones never talk to the cities. They read this repo's published copy from GitHub Pages, plus ParkFreeTO's Toronto closures from GitHub and map tiles from OpenFreeMap.
- Big files are fetched only when the city says they changed: one small request first, then the download.
- Every request of ours says who we are and how to reach us (support@dfgfx.media).
- If a site refuses a request, we leave it alone. That is why there is nothing from open.hamilton.ca, and why streets outside Toronto stay ParkFreeTO's.
