# NB.RYX — Free Fire Like Tool

Simple free like-tool page on top of the RishantAPIs like engine (Flask).
Page: UID + region (BD/IND/BR) -> sends profile likes from the bot pool,
shows before/after like counts. Per-UID 24h cooldown. Credits/bKash can be
added later on this base.

## Run locally
    python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
    ./venv/bin/python gen_accounts.py BD 20     # create bot accounts
    PORT=5001 ./venv/bin/python app.py          # open http://127.0.0.1:5001

## Deploy (Railway)
1. Push this folder to a GitHub repo, Railway -> New Project -> Deploy from repo.
2. Variables: ADMIN_KEY=<your secret>, DATA_DIR=/data (attach a Volume at /data
   so bot accounts + cooldowns survive redeploys).
3. Start command is in Procfile (gunicorn).
4. Create bots after deploy: open
   https://<your-app>.up.railway.app/gen-accounts?key=<ADMIN_KEY>&server=BD&count=20

## Bot names
Bots are named ᴏᴘᴜʀʙᴏ + superscript numbers at character creation.
Change with env BOT_NAME_PREFIX. Names are set once at creation; existing
bots keep their names.

## Honest limits
- Garena guest register + token grant work, but MajorRegister/MajorLogin can
  return HTTP 500 from datacenter IPs (Garena protection) — if bot creation
  fails with 500, retry later or from another host/IP. Likes cannot be sent
  until the pool has working accounts.
- Bot accounts can be flagged/banned by Garena; delivery is never guaranteed.
