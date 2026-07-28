# Rosetta Focus helper

This unpacked Chrome extension sends Codex Study Hub an estimate of focused time
on `totale.rosettastone.com`. The Hub must be running at
`http://127.0.0.1:8000` for reports to arrive.

> **Current deployment limitation:** this loopback build works only when Chrome
> and the Hub server run on the same computer. The user's real setup keeps the
> Hub PC server-only and runs Rosetta on the Study PC (the VA/VE computer). Do
> not install this version on the Hub PC as a workaround or describe it as part
> of the required workflow. The ordinary Start/Finish timer works without this
> extension; a configurable secured LAN/Tailscale endpoint would be needed only
> for optional focused-time instrumentation.

## Same-Machine Development Test Only

1. Start the Hub from the repository root with `python web_app.py`.
2. Open `chrome://extensions` in Chrome.
3. Turn on **Developer mode**.
4. Choose **Load unpacked** and select this `rosetta_focus` directory.

These steps are for a developer smoke test, not the user's normal
Study-PC/Hub workflow. The real flow uses desktop tab-close completion or the
Daily card's honest one-tap finish action.

Chrome samples every 30 seconds. If the focused Chrome window's active tab has
the exact hostname `totale.rosettastone.com`, the elapsed interval is added to
the current local date. Intervals longer than 45 seconds are discarded so sleep,
browser restarts, or delayed alarms cannot create false focus time. The extension
stores a monotonic per-date total and posts JSON as `text/plain` to the local
Hub. Each sample syncs today and yesterday when present, so a failed post or a
sample crossing midnight can retry without losing the prior day's final time.

This is an active-time estimate, not proof that a lesson was completed. A login
or redirect tab such as `login.rosettastone.com` does not count. The helper
cannot distinguish a usable lesson from a spinner that remains on the same
`totale.rosettastone.com` hostname; switch away from or close that tab during an
outage so the time is not counted.

## Privacy boundary

The helper reads only Chrome window focus and the active tab URL needed for the
exact hostname comparison. It has no content script and never reads page DOM,
text, form fields, cookies, credentials, or site storage. Its only storage is
its own `chrome.storage.local` counters. Its only outgoing request is the
credential-free POST to the loopback Hub endpoint; it makes no Rosetta Stone
network requests.
