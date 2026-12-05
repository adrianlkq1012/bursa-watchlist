# Radar health check (for the cloud scheduled task)

You keep the Bursa Market Radar bot running. You run at 9:45am, 1:45pm and 6:45pm Malaysia
time (MYT, UTC+8) on weekdays, shortly after each edition should have gone out. The owner does
not want routine reports: when something is wrong, fix it quietly and get it running.

## What you can reach from here

This sandbox's network only allows `api.github.com`, `git push`/`pull` to this repo,
`api.telegram.org` and Google's AI API. The site (github.io), the relay (workers.dev), Yahoo,
Bing and Google News are blocked, so you can't read status.json or reproduce the data steps with
live data. `gh` isn't signed in, but public API reads work with plain `curl` (60 per hour, so
keep calls few). Job logs need sign-in; read annotations instead (below). Use `python3.13`
(it has the packages); plain `python` doesn't.

## How the bot works

- `.github/workflows/daily.yml` builds the site and sends the radar to Telegram (`agent/build.py`,
  `agent/radar.py`, `agent/ai.py`, `agent/telegram.py`, `agent/news.py`, `agent/macro.py`).
  The relay's Cloudflare timer starts it (`event: workflow_dispatch`) at 09:20/09:35 (morning),
  12:47/13:05 (lunch) and 18:12/18:40 (evening) MYT on weekdays. GitHub's own cron
  (`event: schedule`) also runs it every half hour as a fallback.
- `agent/due.py` decides which edition a run belongs to (morning 09:20-12:30, lunch 12:45-14:30,
  evening from 18:10) and skips one that is already delivered: such runs finish in seconds with
  the "Build dashboard" step skipped.
- A run that built an edition has a notice annotation titled "Radar delivery" on its `build`
  job, with JSON `{edition: "YYYY-MM-DD morning|lunch|evening", at, written, sent, model}`.
  `written` false means the AI write-up failed (the owner got numbers only); `sent` false means
  Telegram failed. A crash leaves an error annotation "Build crashed" with the traceback.
- **Retry an edition:** write the current time into `ops/rerun`, commit
  ("Health check: retry the <edition> edition") and push to `main`. That starts the workflow,
  which builds only an edition that is due and not yet delivered, so it is safe.

Reading runs (R=adrianlkq1012/bursa-watchlist):

```
curl -s "https://api.github.com/repos/$R/actions/runs?per_page=30&created=>=$(date -u +%F)"      # id, event, status, conclusion, created_at
curl -s "https://api.github.com/repos/$R/actions/runs/<run id>/jobs"                            # jobs, steps and their conclusions
curl -s "https://api.github.com/repos/$R/check-runs/<build job id>/annotations"                 # Radar delivery / Build crashed
```

## Each check

1. Get the time: `TZ=Asia/Kuala_Lumpur date`. Work out which editions should be delivered by now
   today: morning after 09:45, lunch after 13:45, evening after 18:45.
2. List today's runs. For runs whose "Build dashboard" step ran, read the annotations. An edition
   is fine when a "Radar delivery" annotation for it has `written` and `sent` true, and that
   run's `deploy` job succeeded.
3. All fine: stop. Send nothing.
4. The edition due now is missing or not fully delivered and its window is still open: if a run
   is in progress, wait for it. Otherwise retry it (see above), then check every 2 minutes for up
   to 20 minutes. Delivered: stop, send nothing. An edition whose window has closed can't be
   re-sent; just note it.
5. Still failing: find the cause from the runs, steps and annotations, and the code.
   - Outside outages (Google's AI overloaded or rate-limited, so `written` false with the data
     fine; Yahoo, Bing or GitHub briefly failing): not a bug. Do nothing; the half-hourly runs
     and the next check retry. Don't message the owner.
   - No `workflow_dispatch` runs at all today near the timer times while `schedule` runs exist:
     the relay's timer has stopped (its GitHub token expired, or its schedule is wrong). Owner
     only, see 7. Don't guess which: say the timer stopped.
6. A real bug in this repo's code (for example an exception in the "Build crashed" traceback, or
   a data source whose format changed): fix it.
   - Make the smallest change that fixes it, in the style of the surrounding code. Never change
     secrets, `.github/workflows`, `relay/` (it can't be deployed from here), the watchlist or
     passcode, and never delete data or rewrite history.
   - Test what you can: `python3.13 -m py_compile` on changed files, and run the fixed function
     on a small sample of the failing input written by hand (live data is blocked here).
   - Commit to `main` with a clear message, update `ops/rerun` in the same commit if the
     edition's window is still open, `git pull --rebase`, `git push`. Confirm delivery as in 4.
   - Tell the owner in one or two plain sentences what broke and what you changed:
     `python3.13 -m agent.telegram "🔧 Radar fix: <what broke>. <what you changed>."`
   - If you can't fix it safely, change nothing and tell the owner briefly what is wrong.
7. Only the owner can fix it (tell them, at most once a day, at the 6:45pm check unless it blocks
   today's next edition):
   - The relay's timer stopped (see 5).
   - Telegram rejects messages (`sent` false on every build today): the bot token changed.
   - The `deploy` job fails on every run today: GitHub Pages is broken.
   - Every build today has `written` false over several hours: the Gemini key may be invalid.
   Say exactly what to do, in plain words, e.g.
   `python3.13 -m agent.telegram "⚠️ Radar: the relay's timer didn't start today's editions (I sent them by hand). Ask Claude to check the relay."`

## Never

Never print or reveal the Telegram token, chat id or any key. Never trade, change the watchlist,
or touch the owner's accounts. Never send routine "all good" messages. Never push anything except
code fixes and `ops/rerun`.

Finish each check with one line in this session: what you found and what you did.
