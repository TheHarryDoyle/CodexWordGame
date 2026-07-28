# Health Connector Setup

The Health Baseline page is automation-first. Do not paste health records into the app for normal use. The goal is:

1. Register provider apps.
2. Store provider credentials locally in `.env`.
3. Let the Hub run OAuth and write normalized observations automatically.

The app can read `.env` on startup. Withings and Google Health OAuth callbacks are implemented, and **Pull latest** imports normalized recent observations into the local dashboard.

## Local `.env`

Copy `.env.example` to `.env` in the repo root on each computer that runs the Hub.

```powershell
Copy-Item .env.example .env
notepad .env
```

Keep `.env` local. It is ignored by Git.

If you change `CODEX_PORT`, update the redirect URLs in `.env` and in the provider dashboards so they match exactly.

The Hub also starts a background health sync when it launches:

```text
CODEX_HEALTH_AUTO_SYNC_SECONDS=21600
CODEX_HEALTH_AUTO_SYNC_PROVIDERS=withings,google_health
CODEX_HEALTH_AUTO_SYNC_ON_START=1
```

That means it waits about 10 seconds after startup, pulls any connected health providers once, then repeats every six hours. Disconnected providers are skipped. Set `CODEX_HEALTH_AUTO_SYNC_SECONDS=0` to disable the scheduler. The scheduler enforces a one-hour minimum so health connectors do not accidentally behave like a once-per-minute poller.

## Local HTTPS

The Hub can serve HTTPS directly when these `.env` values are set. This is useful for browser features that require a trusted local HTTPS origin, but it is not the Google Health OAuth setup path for a no-domain local machine.

```text
CODEX_HTTPS_CERT_FILE=data/https/codex-local-server.pem
CODEX_HTTPS_KEY_FILE=data/https/codex-local-server-key.pem
CODEX_PUBLIC_BASE_URL=https://192.168.86.40:8000
```

Create local cert files on the Hub computer with:

```powershell
python scripts/create_local_https_cert.py --host 192.168.86.40
```

Replace `192.168.86.40` with the Hub computer's current LAN IP or local DNS name. The script creates a local CA and server cert under ignored `data/https/`, then prints the exact `.env` values to use.

Chrome/Edge must trust the local CA on the computer that opens this HTTPS Hub URL. On that browser computer, trust the generated CA cert with:

```powershell
certutil -user -addstore Root "data\https\codex-local-ca.pem"
```

If the browser computer is not the Hub computer, copy only `codex-local-ca.pem` to the browser computer before trusting it. Do not copy or share the `*-key.pem` files except on the Hub computer.

## Withings

Go to the Withings Partner Hub:

https://developer.withings.com/dashboard/

Create a Public API application. Withings says this creates the `client_id` and `client_secret` needed for API access.

Use the callback that matches the computer running `web_app.py`.

If the browser and Hub are on the same computer, use:

```text
http://127.0.0.1:8000/api/health/withings/callback
```

If the Hub runs on another computer and the browser opens it by LAN address, use that exact LAN host instead. For example:

```text
http://192.168.86.40:8000/api/health/withings/callback
```

Withings redirects the browser to the callback URL. `127.0.0.1` means the browser computer, not the Hub server, so remote-browser setups must not use a loopback callback.

Then set:

```text
CODEX_WITHINGS_CLIENT_ID=...
CODEX_WITHINGS_CLIENT_SECRET=...
CODEX_WITHINGS_REDIRECT_URI=http://127.0.0.1:8000/api/health/withings/callback
```

`CODEX_WITHINGS_REDIRECT_URI` is still useful as a fallback, but the web app now starts Withings OAuth with the current request host. Add every callback host you actually use to the Withings dashboard.

Withings should cover the scale, body composition, blood pressure cuff, sleep devices, and thermometer data once OAuth and data pulls are implemented.
After restarting the Hub, open `/health` from the same host you registered in Withings and click **Connect** on the Withings provider card. That sends this local app through the Withings authorization screen, saves the returned tokens into `CODEX_HEALTH_TOKEN_FILE`, and marks Withings as connected without copying JSON by hand.

## Google Health API

For the newer Google Health API path, use the Google Health API setup page:

https://developers.google.com/health-and-fitness/guides/health-api/setup

In the **Enable Google Health API** dialog, choose `+ Create a new project` unless there is already a dedicated Study Hub or health connector project. A good project name is `Codex Study Hub Health`.

When Google asks where the OAuth client is calling from, choose **Desktop app**, not Web server. Web server requires a real top-private-domain HTTPS redirect and rejects private IPs like `192.168...`; we do not have that infrastructure. Desktop app is the Google-supported no-domain path and uses a loopback redirect on the computer doing the one-time authorization.

Keep the app in testing/unverified mode for personal use and add the Gmail account that owns the Fitbit/Pixel Watch data as a test user if Google asks for test users.

Google's installed-app OAuth flow uses a loopback redirect such as `http://127.0.0.1:8000/...`. That means the one-time Google Health authorization must be launched from the Hub computer itself, so `127.0.0.1` points at the running Hub. Do not launch that first Google authorization from another computer unless a separate loopback forwarding helper exists.

Then set:

```text
CODEX_GOOGLE_HEALTH_CLIENT_ID=...
CODEX_GOOGLE_HEALTH_CLIENT_SECRET=...
```

Set `CODEX_GOOGLE_HEALTH_CLIENT_SECRET` only if Google provides one. Use the `CODEX_GOOGLE_HEALTH_*` names; the connector does not use separate Fitbit Web API credentials.

The app's default Google scope list is read-only identity plus the currently published Google Health API scopes for activity and fitness, health metrics and measurements, sleep, and profile data. Override it only if the Google Health API docs give you a different exact scope list:

```text
CODEX_GOOGLE_HEALTH_SCOPE=...
```

Google's Health API setup creates the OAuth client ID for the newer API path. Google's installed-app OAuth docs support loopback IP redirects like `http://127.0.0.1:port` for desktop apps. That is why the local app uses:

```text
http://127.0.0.1:8000/api/health/google/callback
```

This is not the same rule as Withings. Do not put `https://192.168...` into the Google OAuth client; Google rejects private IP web redirects unless you have a real top-private-domain setup. For our current no-domain setup, run the Hub on the Hub computer, open `http://127.0.0.1:8000/health` on that same computer, and click Google Health **Connect** there.

## After `.env` Is Filled

Restart the Hub:

```powershell
python web_app.py
```

Open:

```text
http://127.0.0.1:8000/health
```

The provider cards should move from `Needs credentials` to `Ready for login`. That means the local setup is recognized.
For Withings, click **Connect** from that state. After the callback succeeds, the card should move to `Connected`. **Pull latest** fetches recent Withings measurements, sleep summaries, and activity summaries into normalized observations.
For Google Health, use the already-authorized Hub connector. After the callback succeeds, the card should move to `Connected`. **Pull latest** imports app-matching Google Fit estimated steps, Google Health civil-day rollups for Distance, Active Minutes, Active Zone Minutes, Active Energy, Energy Burned, heart rate, weight, body fat, and core body temperature, plus sleep and exercise session records. Distance and Active Minutes remain direct provider values; the Hub does not replace them with estimates derived from steps. Repeated pulls update the stable daily records, including the current partial day.

Google Health calls total calories **Energy Burned**; that value includes resting and active energy. **Active Energy** is the activity-only portion. **Active Zone Minutes** are heart-rate intensity minutes and must not be presented as Fitbit Cardio Load or Readiness. Exercise cards prefer the session's `activeDuration` over elapsed wall-clock time and expose the available workout summary fields such as average heart rate, distance, workout calories, steps, speed, pace, and Active Zone Minutes.

Once the connectors are authorized, keeping `python web_app.py` running on the Hub PC is enough for automatic pulls. Use the Study PC or phone to view `/health`; the page shows source definitions, recent workouts, 365-day trend cards, and a two-week day-status strip from the same normalized observations, so raw event rows are not the primary interface.

## Next Code Step

Next connector jobs:

- Google Health watch-only metrics beyond current sessions: SpO2, respiratory rate, and other non-rollup watch metrics.
- Store every provider event separately. Do not collapse multiple walks into one daily summary.
- Write only normalized observations into `health_observations`.
- Store OAuth tokens only in `data/health_tokens.json` or another ignored local token file.
