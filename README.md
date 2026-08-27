# Agentic Hyperlocal Ad Activation — Real Client/Server Prototype

This is the upgraded version of the earlier single-file HTML demo: a real
backend service with a real database and a background scheduler, and a
real React frontend that talks to it over HTTP — the actual shape a
production system would have, still running on simulated data since there's
no live Jazz feed or Meta/TikTok connection yet.

What changed from the HTML prototype, concretely: all the decision logic
(planner, governor) now runs server-side and is the only place it lives —
the frontend has none of it, it just displays what the API returns.
Campaign state is persisted in a real SQLite database instead of a
JavaScript array that reset on every page load. And a background scheduler
ticks on its own every few seconds, nudging each campaign's live signal and
recomputing its decision — so campaigns now evolve over time by themselves,
the way an always-on agent actually would, not only when someone drags a
slider.

## Architecture

```
backend/                   Flask API + SQLite + background scheduler
  app/
    catalog.py              Reference data: businesses, physical locations, digital channels — each channel carries
                             an activation_partner (Meta/TikTok Marketing API, or the GroupM Kinetic DOOH partner),
                             and a baseline (daily interactions for physical, daily impressions for digital)
    planner.py               Scores candidates (physical + digital) and splits budget — ported from the original prototype
    governor.py               Reactive decision logic (boost/cut/pause/hold) — one version now covers both channel types
    diagnostics.py            Read-only accountability analysis over a campaign's own decision history:
                               efficiency() is the always-on cost-per-impression/interaction reading;
                               diagnose() is the "and here's why" that fires only when spend outruns results
    activation.py             Turns a governor decision into what each real target actually receives: Meta's/TikTok's
                               own Marketing API payload shape for digital, a programmatic DOOH brief for physical
    agent.py                  "Ask the agent": turns a plain-language request into proposed actions (create/adjust/
                               approve/reject/stop/resume), validated against real ownership and business-rule state,
                               executed only after explicit confirmation. Uses a real Claude tool-use call when
                               ANTHROPIC_API_KEY is set, otherwise falls back to a local rule-based parser — same
                               validate/execute pipeline either way
    auth.py                   Session-based login, password hashing, role scoping (admin vs. a single business's login)
    db.py, repository.py     SQLite persistence, incl. a users table and business-scoped query variants
    scheduler.py             Background thread: ticks live signal values, recomputes and logs decisions
    seed.py                   Seeds four physical demo campaigns and four demo logins on first run; each
                               demo campaign belongs to a real business from catalog.BUSINESSES, and
                               backfill() repairs an older database that still parks them under 'DEMO'
    app.py                    REST API routes — auth, businesses, campaigns, summary/decisions, alerts, review,
                               settings, agent interpret/execute — all role-scoped
  run.py                      Entry point
  requirements.txt

frontend/                  React app shell, calls the backend over REST
  src/
    api.js                    Fetch wrappers for the backend API (session cookie included on every request)
    constants.js               Shared badge/label/formatting maps, incl. per-channel metric labels
                                (Live interactions / Live impressions) and diagnosis-cause labels
    router.js                  Tiny hash-based router incl. a param segment (#/campaigns/C201, #/businesses/B01)
    App.jsx                    Auth gate + app shell: top nav + page switch, role-filtered
    components/LoginPage.jsx   Sign-in screen
    components/TopNav.jsx      Top nav bar: brand, role-filtered links, connection dot,
                                theme toggle, user menu (sign-out)
    components/AgentPanel.jsx  The "Ask the agent" prompt box + propose/confirm/execute turn UI — one
                                implementation, rendered full-page on Agent.jsx and compactly (compact prop)
                                on Overview.jsx, so the flow only exists once
    components/charts/         Hand-rolled SVG charts (TrendChart, MixBar) — dataviz-skill palette/mark specs, no
                                charting library available to install in this sandbox
    pages/Overview.jsx          KPI tiles, an embedded compact Ask-the-agent panel, channel-mix chart, recent
                                 activity feed (links into campaign detail)
    pages/Plan.jsx               Business picker, plan generation, activation (admin only)
    pages/LiveCampaigns.jsx      Polls the API; sortable table of every live campaign, expanding in place
                                  into decision / efficiency / activation detail + an override slider
    pages/Businesses.jsx         Sortable table of every business + live stats, channel split and target
                                  audience (admin only) — links into Business detail
    pages/BusinessDetail.jsx     One business's channel mix + full campaign list — links into Campaign detail
    pages/CampaignDetail.jsx     One campaign's live-vs-baseline trend chart, latest decision, a "Performance
                                  diagnosis" card when spend has outpaced results, full history
    pages/Alerts.jsx             Held-for-approval, paused, and diminishing-returns campaigns — approve/reject
                                  a held boost from here
    pages/Settings.jsx           Per-business overrides of the governor's thresholds (spike/drop %, auto boost/cut caps)
    pages/Agent.jsx               Full-page "Ask the agent" view (renders AgentPanel)
    pages/History.jsx            Full decision audit trail across every campaign
    styles.css                 Dark-first design system: flat surfaces, hairline borders, the data-table
                                system, validated dataviz palette for channel/status color (see Design)
  dist/                       Pre-built, ready to serve as-is
  package.json, build.sh      To rebuild from source
```

This is a real multi-page app with real depth, not a single scrolling dashboard: Overview, Plan,
Live Campaigns, Businesses, and Decision History at the top level, and a click-through path underneath —
Overview → a campaign, Live Campaigns → a business or a campaign, Businesses → a business → one of its
campaigns — each with its own URL. Overview aggregates spend and campaign counts server-side (`/api/summary`)
and shows the most recent automated decisions across every campaign; Business detail rolls up one business's
own campaigns and channel mix; Campaign detail charts that one campaign's live signal against its baseline
over real time, from real decision history, not synthetic data. History is the full audit trail, also
server-side, also real — every row is a `decisions` table entry, not something reconstructed client-side.

## Logging in

The app now sits behind a real login, because a platform a client might actually use can't show every
business's data to everyone who opens it. Two roles: **admin** (an internal Jazz/agency seat — sees and can
plan for every business) and **client** (a single business's own login — scoped server-side to just that
business's campaigns; a client can't see or fetch another business's data no matter what it sends). Demo
logins, seeded fresh every time the database resets:

| Username | Password | Role | Scope |
|---|---|---|---|
| `admin` | `admin123` | admin | Every business |
| `urbanthreads` | `urban123` | client | UrbanThreads only |
| `quickbite` | `quick123` | client | QuickBite Express only |
| `techhub` | `tech123` | client | TechHub Mobile only |

A client login doesn't see **Plan a campaign** or **Businesses** in the nav at all — those are admin
actions. This is a prototype-scale version of real auth (a signed session cookie, hashed passwords) rather
than a demo toggle; a production rollout would add invites/password reset on top, not replace this shape.

## Running it

You need two things running at once: the backend API and the frontend
files being served.

**1. Backend**
```
cd backend
pip install -r requirements.txt
python3 run.py
```
This starts the API on `http://localhost:5001`, seeds the four original
demo campaigns into a fresh SQLite database on first run (`backend/data/platform.db`),
and starts the background scheduler — campaigns will start drifting and
re-deciding on their own within a few seconds, logged to the `decisions`
table.

**2. Frontend**

The `frontend/dist/` folder is already built and ready to serve as-is —
no npm install needed to just run it:
```
cd frontend/dist
python3 -m http.server 5173
```
Then open `http://localhost:5173/index.html`.

To rebuild the frontend from source after changing something in `src/`
(requires internet access to install React/esbuild, unlike this sandbox):
```
cd frontend
npm install
npm run build
```

## Automated vs. recommend-only, and why that split exists

Every campaign carries an `execution_mode`: `automated` for digital channels, `recommend_only` for physical
ones. This isn't a demo toggle — it reflects a real constraint. Meta and TikTok both expose a Marketing API
that a real integration could call directly, so a digital decision can genuinely execute itself. Jazz doesn't
own or control physical screens, though — a mall kiosk or bus-shelter panel is inventory sold through a DOOH
partner (GroupM/Kinetic run programmatic DOOH in Pakistan today), so a physical decision is honestly a
*brief* prepared for that partner to place, not something this system can push live on its own yet. The
"Show API instruction" / "Show activation brief" panel on each campaign reflects this: digital campaigns show
a payload shaped like Meta's or TikTok's own API fields (`daily_budget`, `adset_id`, `operation_status`, …);
physical campaigns show a DOOH-style brief (`inventory_id`, `flight_status`, `daypart_weighting`, …). Neither
is sent anywhere yet, but the shape is what a real write-integration would need, which is the point.

Every physical campaign also surfaces a short data-sourcing note when its instruction panel is open: the live
interaction signal is aggregated and anonymized, never individual-level — the same posture Jazz's existing
Quantica analytics product already takes with its own footfall data, and worth stating explicitly rather than
leaving implicit.

## Two different metrics, on purpose

Physical placements track **interactions** — a daily count of people the venue/screen actually reached.
Digital channels track **impressions** — a daily count of times the ad was served. Both are counts a real
budget increase should mechanically move (more spend → more inventory bought → a higher count), which is
what makes them meaningful to compare against a baseline and, over time, against their own budget history.
`catalog.py` gives every location and channel a `baseline_interactions`/`baseline_impressions` value; the
governor compares the live count against that baseline the same way regardless of which kind of channel
it's looking at.

## Ask the agent

Every page has access to a plain-language box: describe what you want ("Start a campaign for UrbanThreads,
keep it under Rs 30,000/day", "Approve anything held for approval") and it proposes exactly what it would
do — never executing anything until you confirm. A compact version sits at the top of **Overview**; the full
version with complete turn history lives on its own **Agent** page. Confirming re-validates every action
server-side against real ownership and business-rule state, exactly like any other request — nothing about
where the action came from is trusted just because a model or parser proposed it. Set `ANTHROPIC_API_KEY` in
the backend's environment for real natural-language understanding via Claude; without a key it runs on a
small local rule-based parser instead, so the feature works with zero setup and zero cost, and upgrades
automatically the moment a key is added.

## The accountability metric: is the budget working?

Two layers, deliberately split, because they answer different questions and one of them has to be on
screen *all the time*:

**The always-on reading** (`diagnostics.efficiency()`) is **cost per impression** (digital) or **cost per
interaction** (physical) — budget divided by the signal it actually bought. Falling cost means the same
rupee is buying more, which is what "working" concretely means. It compares the recent half of the window
against the earlier half and returns one of *improving / steady / worsening*, always, for every campaign
with a few checks logged. It appears in three places: a headline tile on **Overview** ("2 getting cheaper",
rolled up across the portfolio), a chip on every card in **Live campaigns** (`↓ Rs 0.64/interaction`), and a
full "Is this budget working?" card on **Campaign detail** with the now/was/change figures.

**The explanation** (`diagnostics.diagnose()`, below) only speaks up when spend rose and the payoff didn't
follow — that's the "and here's *why*" layer. The two share one history read and the same window split, so
they can never disagree about direction.

Colour follows the verdict, never the sign: a *falling* number is green because falling cost is good. Every
use pairs the colour with an arrow and words, so the state never rides on hue alone.

One performance note: showing a per-campaign reading on a list that polls every few seconds would normally
mean one history query per campaign per poll. `repository.recent_decisions_by_campaign()` fetches the last
N decisions for *every* campaign in a single windowed query instead, so the whole Live Campaigns list and
the Overview rollup each cost one extra query, not one per campaign.

## Diagnosis: catching diminishing returns

A campaign can look perfectly healthy tick-by-tick — no drop, no pause — while quietly spending an
increasing budget on a flat signal. `diagnostics.py` answers a different question than the governor's
tick-by-tick decision does: over a campaign's last several automated checks, has spend actually been buying
more interactions or impressions, and if not, why not. It's a pure, read-only heuristic over decision
history that's already being logged, not a new data source: when budget has genuinely risen in that window
without a matching lift in the signal, it classifies a likely cause — a creative that ran its course
(**creative fatigue**, if a creative switch happened recently), a physical venue already reaching everyone
passing through it (**inventory ceiling**), a digital audience already fully saturated (**audience
saturation**), or a generic **diminishing returns** flag when the pattern doesn't cleanly fit those. It
surfaces two places: a "Diminishing returns" section on **Alerts**, alongside held-for-approval and paused
campaigns, and a full "Accountability check" card on that campaign's **detail page**. It's computed on
demand (not on the frequently-polled Live Campaigns list) so it doesn't add a query to every few-second
poll — only the two views that actually display it ask for it.

The digital/impressions case is the sharpest version of this story, since a digital audience is something
this system actually knows the shape of (see Demographic targeting below): when impressions to a business's
target age range go flat while budget keeps climbing, the explanation names that segment directly rather
than saying "the audience" generically, and the card adds one more figure beyond budget-change and
signal-change — **cost per impression** (or per interaction, physical side), the closest thing to a direct
answer to "is this money working."

## Demographic targeting

Every business carries a `target_demographic` — an age range, a gender selection, and a short description of
who it is — alongside its existing interest tags. It is **editable from the UI**, under
**Settings → Audience targeting**: `catalog.py` holds the default, an override lives in the
`business_settings` table, and `catalog.resolve_demographic()` merges the two. Everything that consumes
targeting goes through that resolver, so changing the range on the Settings page immediately changes the
planner's scoring, the fit badges, the Meta/TikTok payloads, and the saturation diagnosis together — the UI
can't end up claiming one audience while the payload sends another.

Where it shows up: the editable form on **Settings** (with a live "currently targeting ages 18–34 · all
genders" summary), a "Who this is aimed at" card on every **campaign detail** page, a fit badge on each
physical recommendation in **Plan a campaign**, and the target profile on **Business detail**.

That one field does two different jobs depending on the channel:

For **digital** channels, it's applied directly. `activation.py` builds a real `targeting` block into the
Meta/TikTok instruction payload from it, in each platform's own spelling: Meta takes
`age_min`/`age_max` plus a numeric `genders` list (`[1,2]` = everyone, `[2]` = women), while TikTok takes
fixed age buckets rather than a range plus a string enum — so `activation.py` maps the business's range onto
the buckets it overlaps (`AGE_18_24`, `AGE_25_34`, …) and its gender onto `GENDER_FEMALE`/`GENDER_MALE`/
`GENDER_UNLIMITED`. Open "Show API instruction" on any digital campaign's detail page to see it as it would
actually be sent.

For **physical** locations, there's no audience to aim at — a mall screen shows the same ad to whoever
passes it — so instead each location carries its own `demographic_profile` (an estimated age-band split of
who actually passes through it), and `catalog.py`'s `demographic_fit()` scores how much that location's
foot traffic overlaps the business's target range. That score (High/Medium/Low, plus a percentage) shows up
three places: as a badge next to each physical recommendation on **Plan a campaign**, folded into the
planner's own ranking (a poor age fit quietly discounts a location's score, alongside the existing interest-tag
and cost-efficiency factors — it doesn't disqualify a location outright, since the tag match already does
real filtering), and in the DOOH activation brief as `target_demographic_fit`. A business's full target
profile is also shown on its own **Business detail** page.

## What to actually do once it's running

Log in as `admin` first. Start on **Overview** for the current state of the world — active campaign count,
authorized daily spend, a compact "Ask the agent" box, a physical-vs-digital spend chart, and the most recent
automated decisions. Go to **Plan a campaign**, pick a business, generate a plan, and activate it — the
recommended locations and platforms become real rows in the database and immediately start showing up under
**Live campaigns**, reacting to their live signal exactly like the four seeded demo campaigns. Drag a "Live
interactions" / "Live impressions" slider on any campaign to force a scenario (a spike, a collapse) and watch
the decision update immediately; release it and the background scheduler picks up from wherever you left it
and keeps drifting on its own.

Click a campaign's name (from Live Campaigns, Overview's recent activity, or a business's campaign list) to
open its **detail page** — a real trend chart of its live signal against its baseline, built from actual
logged decisions, not synthetic data; give it a minute or two after activating for enough points to chart a
real shape, and watch for a "Performance diagnosis" card if spend has outpaced results. Click a business's
name to see its **Business detail** page: its own channel-mix chart and its full campaign list, or reach the
same list of every business via the **Businesses** page. Check **Alerts** for anything currently needing a
human — held-for-approval boosts, paused campaigns, diminishing-returns flags — and **Decision history** for
the full audit trail across every campaign. Restart the backend and everything — campaigns, budgets, decision
history, logins — is still there, unlike the old HTML version.

Then log out and log back in as `urbanthreads` (or any other client login) to see the same platform scoped to
one business only — no Plan or Businesses page, no other business's campaigns reachable by any link or direct
URL.

## Design

The UI is **dark-first and flat**. `:root` in `styles.css` *is* the dark theme; `[data-theme="light"]` is the
override. Light is supported and tested, but the product is composed for dark — which is why `index.html`
paints a dark canvas before the stylesheet parses (otherwise you get one white frame on load).

Four rules shape everything:

- **Depth comes from a hairline border and a small step in surface lightness** — not from blur, glow, or a
  large shadow. Shadows appear only on things that genuinely float: dropdowns, tooltips, the login card.
- **Radii are small** (6–12px). Large pill radii read as marketing; small radii read as software.
- **Surfaces stay close to the validated dataviz surfaces** (`#1a1a19` dark / `#fcfcfb` light), so the
  categorical palette's contrast and CVD results still hold rather than being invalidated by the theme.
- **Every figure in a table or stat is `tabular-nums`**, so columns of numbers line up on the decimal.

The typeface is **Plus Jakarta Sans**, linked from Google Fonts in `index.html` (with `preconnect` on both
Google hosts to save a round trip, and `display=swap`). It is deliberately *not* bundled: the sandbox this
was built in has no outbound network, so there was no way to vendor the font files. The fallback stack is
metric-tolerant and nothing is positioned to a glyph width — if the font never loads (offline demo, blocked
CDN, corporate proxy) the app renders in the system UI font and simply looks like it did before, rather than
breaking. That was verified by re-running every page at three viewport widths under a font materially wider
than Jakarta, checking for horizontal overflow and clipped text.

Records are shown as **data tables**, not stacked cards. Live Campaigns and Businesses are sortable tables —
one row per record, expanding in place into a full-width detail panel rather than a modal, so the surrounding
rows stay visible for comparison. On a narrow screen the table keeps readable column widths and the wrapper
scrolls sideways instead of crushing every column. Cards are still used where the content genuinely is one
object (campaign detail, settings, the planner).

Navigation is a **top bar**, not a sidebar — brand on the left, links in the middle, a connection dot / theme
toggle / user menu on the right, and full-width content underneath. On narrow screens the links drop to their
own horizontally-scrollable row.

Color roles are kept deliberately separate: the blue/orange that mean *digital* and *physical* in charts and
pills are never reused as UI chrome, so "this is a digital campaign" and "this is clickable" can't be
confused. Buttons, links, the active nav state, and focus rings all use a separate indigo accent. Green is
scarcer still — reserved for affirmative commits (approve / activate / confirm) and for good status, never
for a neutral utility action like Export, which uses the ghost button.

None of this touches the data or the API shape — it's `styles.css`, the two pages that became tables, and a
theme-default change in `App.jsx`. Every other page component kept its class names.

## Charts

The trend chart (Campaign detail) and the channel-mix bar (Overview, Business detail) are hand-rolled SVG —
no charting library was installable in the sandbox this was built in (see the note below), so they're built
directly to the dataviz skill's mark specs rather than pulled from a package: a 2px round-joined line, an 8px
end marker with a direct value label, hairline recessive gridlines, a mandatory legend for the two-series
trend chart, and a hover crosshair + tooltip — a line chart is interactive by default, not as an add-on.
Colors are the same validated categorical palette already used for the digital/physical pill elsewhere (slot
1 blue for digital, slot 2 orange for physical), so a new chart never introduces an off-palette color. On a
normal machine with npm access, swapping these for Recharts/visx/etc. is a straightforward drop-in — nothing
in the API responses is chart-library-specific, they're just point arrays.

## What this proves, and what it still doesn't

This validates the architecture question — decision logic server-side,
real persistence, an always-on reactive loop, a thin client — without
requiring the two hardest real-world integrations yet. It's still running
on simulated signal data (`catalog.py`'s baseline interaction/impression
numbers, nudged randomly by the scheduler) rather than a real feed from Jazz's
network or real reads from Meta's/TikTok's Marketing APIs, and it doesn't
write anything back to a real ad platform or DOOH partner system — the
"instruction" JSON block on each campaign card is exactly what a real
write-integration would send, same as the original prototype, just not
actually sent anywhere. Those two integrations are genuinely the next
pieces of work, and they're separable from everything built here: the
signal source and the activation target can both be swapped out without
touching the planner or governor logic at all.

## A note on how this was built

This backend and frontend were built without any package-manager network
access available in the build environment (pip/npm were both blocked), so
the choices reflect what was actually installable there: Flask over
FastAPI, raw `sqlite3` over an ORM, a plain `threading` loop over
APScheduler, and esbuild (found bundled inside another installed tool)
over Vite for bundling React. The nav icons use `react-icons`,
also resolved from a local install rather than a fresh npm fetch. None of
these are compromises for a prototype at this scale — they're reasonable
production choices on their own — but on a normal machine with internet
access, `requirements.txt` and `package.json` list the same intent using
the more standard tooling (Flask still recommended; Vite would be a fine
swap for esbuild if preferred).
