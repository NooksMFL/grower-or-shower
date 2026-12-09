# Grower or Shower — Season 19

A new Streamlit competition. Season 18 results are preserved separately.

## Existing Streamlit site
The existing `season18/app.py` entrypoint opens Season 19 by default and offers
Season 18 in the sidebar. No new hosting account is required.

For a separate Streamlit app, select repository `NooksMFL/grower-or-shower`,
branch `main`, entrypoint `season19/app.py`.

## Organiser setup
In Streamlit → App settings → Secrets, add:

```toml
ORGANISER_PASSWORD = "choose-a-long-private-password"
GITHUB_TOKEN = "your-fine-grained-github-token"
```

Limit the token to this repository. Grant Contents read/write and Actions write
(the latter lets the Scan button request a workflow). Never commit these secrets.
Without these settings, the public page works but organiser editing is disabled.

Add each entrant using their MFL link. Current attributes are captured once as
starting values and dated visibly. Nothing is imported from Season 18. There is
no facility to reset a baseline. Confirm competition deadlines and prize rules
before registration: the app explicitly labels these as awaiting confirmation.

## Data and updates
Saved data: branch `season19-live`, file `season19/live/grower.json`.
The hourly `grower19.yml` workflow updates current profiles only. API errors retain
saved profiles, stop further requests and leave the completed-scan timestamp
unchanged. GitHub schedules can run late; actual check times are displayed.
Concurrent updates are rejected rather than overwriting another saved revision.
The public app reloads saved data on Refresh (cache at most 60 seconds).

Every save has Git history. Download JSON backups from Organiser and CSV from the
leaderboard. To restore an older version, review and restore the Season 19 data
file on its branch using GitHub; this is intentionally not a public upload action.

## Run locally
`pip install -r season19/requirements.txt`

`streamlit run season19/app.py`

## Checks
`python -m unittest discover -s season19/tests`
