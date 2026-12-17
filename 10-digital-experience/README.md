# Module 10: Digital experience (RUM, Session Replay, Synthetic)

> **Goal:** measure what real users experience, replay what they did, and test from the outside before users notice.

## Why it matters
Backend dashboards can be green while users suffer: a slow third-party script, a broken button, a CDN issue in one country. Digital experience monitoring is where you see the user's truth, and it's how you put a business number (abandoned carts) on a technical problem.

## 1. Real User Monitoring (RUM)
- RUM captures all end-user data as **user events** (table `user.events`) grouped into **user sessions** (`user.sessions`). Unlike **RUM Classic**, there's no limit on user actions per session, and interactions aren't forced into request-based "user actions".
- Frontends: **web frontends** (HTML pages, single-page apps) and **mobile frontends** (native and cross-platform apps).
- Apps: **Experience Vitals** (entry point for web and mobile frontend monitoring), **Users & Sessions**, **Error Inspector**.
- Experience Vitals shows **Core Web Vitals**: LCP (loading), INP (interactivity), CLS (visual stability); FID also appears. For mobile, app start duration.

### Getting the RUM JavaScript into pages
| Approach | How | When |
|---|---|---|
| **Automatic injection** | OneAgent in Full-Stack mode on the web/app tier injects the RUM JavaScript into HTML responses (restart the process after OneAgent deployment) | you run OneAgent on the servers that render HTML |
| **Agentless RUM** | you insert the RUM JavaScript snippet into each page yourself | static sites, CDNs, SaaS frontends, no OneAgent on the web tier |

Requirements to remember: RUM JavaScript **1.329+**; OneAgent **1.331+** for full frontend-to-backend linking. With linking, a user's click connects to the backend trace: from "this button is slow" to "this SQL query".

```dql
describe user.events
```
```dql
fetch user.events, from: -1h
| limit 20
```

## 2. Session Replay
- Captures and replays a user's session visually: what they saw, clicked and typed (masked). Generally available (the preview label was removed on 27 July 2026).
- **Privacy**: masking is configurable; playing back sessions **without** masking requires the optional permission `session-replay:sessions:replay-without-masking`. Mask by default, unmask by exception.
- Not supported for Cordova, React Native, Flutter, Xamarin and .NET MAUI apps.
- Use it for "can't reproduce" bugs and conversion funnel drop-offs, never as user surveillance. Agree the policy with legal/privacy first.

## 3. Synthetic monitoring
- Scripted checks from outside, on a schedule, whether or not real users are active: availability at 3 a.m., SLA proof, pre-production checks, third-party API checks.
- Monitor types: **HTTP monitors** (API/endpoint checks), **browser monitors** (a real browser loads a page or runs a scripted journey), **NAM monitors** (network availability).
- Monitors run from **locations**: Dynatrace-operated public locations for internet-facing apps, and private locations you host for internal apps (check the current Synthetic docs for how private locations are deployed in your environment).
- See results in the **Synthetic** app; trigger monitors on demand from Workflows ("Synthetic for Workflows"), e.g. a smoke test after a deployment.

## 4. RUM vs Synthetic
| | RUM | Synthetic |
|---|---|---|
| Traffic | real users | scripted robots |
| Coverage | only what users do, when they do it | only what you script, 24/7 |
| Best for | actual experience, segments (browser, geo, device), business impact | availability, SLAs, regressions before users arrive, third parties |
| Noise | real-world variance | stable baseline |

Pros use both: Synthetic to *detect* (stable signal, 24/7), RUM to *quantify impact*.

## Hands-on (trial)
1. Put a static HTML page in front of TrailKart's storefront (or any test site you own), set up **agentless RUM** from Experience Vitals, click around, and find your session in Users & Sessions.
2. Create an **HTTP monitor** for `GET /products` on a publicly reachable TrailKart (e.g. a cheap VM), every 5 minutes from two locations. Turn on payments chaos and see which signals change (hint: `/products` doesn't call payments; why does that matter for monitor design?).
3. Write down the masking rules you'd apply to TrailKart's checkout form.

## Pro tips & traps
- **Monitor the journey that makes money** (search → cart → checkout), not just the home page.
- Browser monitors break when the UI changes. Use stable selectors and own them like tests.
- A spike in "errors" on RUM may be a browser extension or a bot. Segment by browser and user type before panicking.

## Check yourself
<details><summary>1. Your marketing site is on a SaaS CMS where you can't install anything. RUM option?</summary>Agentless RUM: insert the RUM JavaScript snippet into the site's pages.</details>
<details><summary>2. Login fails only at night when no one is using it. Which tool would have caught it?</summary>Synthetic: a scheduled browser or HTTP monitor runs regardless of traffic.</details>
<details><summary>3. Who should be allowed to replay sessions without masking?</summary>Almost no one: it requires `session-replay:sessions:replay-without-masking`. Grant it narrowly, by policy, with a documented purpose.</details>

## Sources
- Real User Monitoring: https://docs.dynatrace.com/latest/observe/digital-experience.md
- Experience Vitals: https://docs.dynatrace.com/latest/observe/digital-experience/experience-vitals.md
- Web frontends setup: https://docs.dynatrace.com/latest/observe/digital-experience/web-frontends/initial-setup.md
- Session Replay: https://docs.dynatrace.com/latest/observe/session-replay.md
- Synthetic: https://docs.dynatrace.com/latest/observe/synthetic.md
