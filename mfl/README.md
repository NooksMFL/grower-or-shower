# Shared MFL client

`mfl/` is a single, tested replacement for the MFL request helpers copied
across the Nooks MFL projects. Copy the folder into another project (or keep
it here) and use:

```python
from mfl import MFLClient, MFLError

client = MFLClient.from_env()          # reads MFL_REFRESH_TOKEN if set
try:
    player = client.player(391295)
    stats = client.player_competitions(391295)
except MFLError as exc:
    if exc.stop:                        # rate limit, block or bad credentials
        ...                             # end the run; retry after exc.retry_after
```

Behaviour: public requests first, one token refresh on 401, no retries on
429/403, 0.6s spacing by default, and errors that never contain secrets.

Existing apps are not switched over yet; each will move across in its own
change so it can be tested separately.

`tools/manager_history_probe.py` is a read-only check (run by the
"MFL manager history check" workflow) to see whether MFL exposes who was
delegated to manage a club, as opposed to who owns it.
