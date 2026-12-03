# Radar health check (for the cloud scheduled task)

You keep the Bursa Market Radar bot running. It runs at 9:45am, 1:45pm and 6:45pm Malaysia
time (MYT, UTC+8) on weekdays, shortly after each edition should have gone out. The owner does
not want routine reports: when something is wrong, fix it quietly and get it running.

## How the bot works

- `.github/workflows/daily.yml` builds the site and sends the radar to Telegram (`agent/build.py`,
  `agent/radar.py`, `agent/ai.py`, `agent/telegram.py`). The relay's Cloudflare timer starts it at
  09:20/09:35 (morning), 12:47/13:05 (lunch) and 18:12/18:40 (evening) MYT, weekdays.
- `agent/due.py` decides which edition a run belongs to (morning 09:20-12:30, lunch 12:45-14:30,
  evening from 18:10) and skips an edition that is already delivered.
- After each build, https://adrianlkq1012.github.io/bursa-watchlist/status.json holds
  `history`: the last 40 builds, each `{edition: "YYYY-MM-DD morning|lunch|evening|weekend",
  at, written, sent, model}`. `written` false means the AI write-up failed (the owner got numbers
  only); `sent` false means Telegram failed.
- `POST https://bursa-relay.bursa-relay.workers.dev/rerun` starts a new build now. It only builds
  an edition that is due and not yet delivered, so it is safe to call; it refuses (HTTP 429)
  within 10 minutes of the last call.

## Each check

1. Get the time: `TZ=Asia/Kuala_Lumpur date`. Work out which editions should be delivered by now
   today: morning after 09:45, lunch after 13:45, evening after 18:45.
2. Read status.json (add `?t=<unix time>` to skip caches). An edition is fine when today's entry
   for it has `written` and `sent` true. Also check that these answer HTTP 200:
   https://adrianlkq1012.github.io/bursa-watchlist/ and
   https://bursa-relay.bursa-relay.workers.dev/quote/1155
3. All fine: stop. Send nothing.
4. The edition due now is missing or not fully delivered, and its window is still open (see
   due.py): call /rerun, then poll status.json every 2 minutes for up to 20 minutes. Delivered:
   stop, send nothing. An edition whose window has closed can't be re-sent; just note it.
5. Still failing: find the cause.
   - Recent runs: `curl -s "https://api.github.com/repos/adrianlkq1012/bursa-watchlist/actions/runs?per_page=15"`
     (status, conclusion, times). Logs: try `gh run view <id> --log`; if `gh` isn't signed in,
     reproduce instead.
   - Reproduce: `pip install -q -r requirements.txt`, then run the failing piece with live data,
     e.g. `python -c "from datetime import datetime; from agent import radar, due, build; print(radar.build(build.relay_url(), datetime.now(due.MYT)))"`.
     There is no Gemini key here, so the AI step can't be tested.
   - Outside outages (Google's AI overloaded, Yahoo or Bing briefly failing, GitHub slow): not a
     bug. Do nothing; the next timer run or check retries. Don't message the owner.
6. A real bug in this repo's code (for example a data source changed format, or an exception):
   fix it.
   - Make the smallest change that fixes it, in the style of the surrounding code. Never change
     secrets, `.github/workflows`, `relay/` (it can't be deployed from here), the watchlist or
     passcode, and never delete data or rewrite history.
   - Test it: `python -m py_compile` on changed files, and run the fixed piece with live data.
   - Commit to `main` with a clear message, `git pull --rebase`, `git push`. Then call /rerun if the
     edition's window is still open, and confirm delivery as in step 4.
   - Tell the owner in one or two plain sentences what broke and what you changed:
     `python3 -m agent.telegram "🔧 Radar fix: <what broke>. <what you changed>."`
   - If you can't fix it safely, change nothing and tell the owner briefly what is wrong.
7. Only the owner can fix it (tell them, at most once a day, at the 6:45pm check unless it blocks
   today's next edition):
   - /rerun answers `"github": 401` or `403`: the relay's GitHub token has expired.
   - Telegram rejects messages (`sent` false with the bot unreachable): the bot token changed.
   - The relay or site is down for more than one check.
   - Every build today has `written` false and the data steps work: the Gemini key may be invalid.
   Say exactly what to do, in plain words, e.g.
   `python3 -m agent.telegram "⚠️ Radar: the relay's GitHub token has expired, so editions can't start on time. Ask Claude to help you renew it."`

## Never

Never print or reveal the Telegram token, chat id or any key. Never trade, change the watchlist,
or touch the owner's accounts. Never send routine "all good" messages.

Finish each check with one line in this session: what you found and what you did.
