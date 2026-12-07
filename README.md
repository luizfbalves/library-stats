# library-stats

Once a day, reads how many seeders and leechers each Nintendo Switch topic on rutracker
(forum 1605) has, and keeps them in `library_stats.json` for a game library.

```json
{
  "6512345": {"seeds": 41, "leeches": 3, "updated_at": "2026-12-07T05:17:42Z"}
}
```

## What a run does

- Reads about ten pages of the tracker search, `tracker.php?f=1605`: the first pages sorted
  by seeders and by downloads, a few by registration date, and last the three newest pages
  again. It pauses 2 to 5 seconds between pages.
- Joins them with the previous file. A topic read today gets today's counts. One not read
  keeps its old counts and `updated_at`. One not read for 30 days is dropped.
- A Cloudflare challenge, an expired login or a page in an unknown layout stops the run with
  an error. The previous file stays as it was.

## Setup

1. Sign in to rutracker in a browser with the account for this job. Copy the values of the
   `bb_session` and `bb_guid` cookies.
2. In this repository: Settings → Secrets and variables → Actions → New repository secret.
   Name it `RUTRACKER_COOKIES`, with the value `bb_session=...; bb_guid=...`.
3. Actions → Daily stats → Run workflow, to check it. Then it runs every day at 05:17 UTC
   and commits `library_stats.json` only when it changed.

When the login expires, the run fails with "the tracker asked for a login". Update the secret.

## Using the file

The file's address, for an app that reads it:

```
https://raw.githubusercontent.com/luizfbalves/library-stats/main/library_stats.json
```

## Locally

```sh
pip install -r requirements.txt
python -m unittest discover -s tests -t .
python -m library_stats.run --dry-run --offline some/folder   # no network: pages from <slice>-<page>.html
RUTRACKER_COOKIES="bb_session=...; bb_guid=..." python -m library_stats.run --dry-run
```
