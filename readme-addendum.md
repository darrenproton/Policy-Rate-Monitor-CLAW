# Addendum — How this repo was built: an autonomous single-prompt experiment

This addendum is the honest, detailed story of how the code in this repository came to exist. It is
**not** a hand-written project. It is the output of an experiment: *how good a real, deployable
web-app can an autonomous coding agent produce from a single prompt, with no further help?*

It is the third of three takes on the same BIS exercise, deliberately built three different ways:

| Repo | Approach | Who wrote it |
|------|----------|--------------|
| **PYTHON** | A `fetch → transform → report` CLI | Architected and built stage-by-stage, with AI assistance under direction |
| **BASH** | A single self-contained shell script (a port of the Python design) | Generated in one pass from a port prompt, then reviewed |
| **CLAW** *(this repo)* | A self-hosting **web app** with an interactive chart | Built **entirely autonomously by OpenClaw** from one prompt — the subject of this addendum |

The point of the three-way split is to compare *modes of working*: a human-driven build, a
single-pass port, and a fully autonomous agent. This file documents the third.

---

## What is OpenClaw?

**OpenClaw** is a self-hosted coding-agent server running on my own machine (`blade.lan`). It is an
agentic harness — like a headless Claude Code — that can plan, write files, run shells, spawn
**subagents**, build and run **Docker** stacks, and drive a **headless browser**. It routes its
model calls through **OpenRouter**, so a single run can mix several frontier models: a strong
**orchestrator** model that plans and delegates, and cheaper/faster **subagent** models that do
parallel implementation work.

For this run the orchestrator was **Claude Opus 4.6** and the subagents were largely **Claude
Sonnet 4.6**, with a little GPT-5 Mini in the mix (see the cost breakdown below).

---

## The experiment design

The rules were set up deliberately to make this a clean test of autonomous capability:

1. **One prompt, then hands-off.** I prepared the project folder and gave OpenClaw the exercise
   brief and the two BIS URLs (the bulk-download page and the ZIP). Then I sent a single build
   prompt and did **not** intervene on *how* to do the work.
2. **The prompt says *what*, never *how*.** It specifies the task, the web-app interface, Docker
   self-hosting, the interactive-chart extension, and — critically — that the agent must **deploy
   and verify the result itself**. It does *not* tell it about the CSV quoting trap, the `XM`
   euro-area code, how to structure the modules, or how to draw the chart. Discovering those is the
   test.
3. **The extension was changed on purpose.** Instead of the brief's optional SDMX / speeches
   extensions, this build's extension is an **interactive canvas chart**: click-drag a box to set a
   new date range, plus zoom in / out / reset.
4. **Cost was no object.** The instruction was explicitly to use as many subagents and as much
   reasoning as needed to make it excellent — the question was *quality ceiling in one pass*, not
   efficiency.

> The full prompt, the brief, and the complete back-and-forth are preserved verbatim in
> [`documentation/openclaw-response.md`](documentation/openclaw-response.md).

---

## What OpenClaw actually did (the play-by-play)

Working entirely on its own, the agent:

1. **Inspected the data first.** It downloaded and eyeballed the real CSV — *"~729K rows, 18
   columns, 50 countries"* — and immediately flagged the domain trap on its own:
   *"Note: Euro area is XM not EA. The exercise says EA but we'll alias that."*
2. **Wrote a plan** ([`PLAN.md`](PLAN.md)) and **decomposed the work into three parallel
   subagents**:
   - `core-python` — the data pipeline (`fetcher`, `parser`, `analysis`, `report`) + generating the
     `out/` artifacts;
   - `frontend` — the interactive canvas chart;
   - `api-and-tests` — the FastAPI app + the unit tests.
3. **Prepared Docker and the git repo in parallel** while the subagents ran.
4. **Self-deployed.** It built the image and ran the container (`docker compose up`), waited for the
   ~466MB CSV to download and parse on startup, and confirmed the server was healthy on port 8347.
5. **Self-verified with a real browser.** It installed **Playwright**, wrote a verification script
   that loads the page, performs a click-drag box-selection and the zoom actions, and **takes
   screenshots** — then *looked at the screenshots* to confirm the interactions worked.

The headline result it reported:

> ✅ BIS Policy Rate Monitor — Complete & Deployed. Live app on `:8347`, container healthy. Drag-to-zoom ✅, Zoom In/Out ✅, Reset ✅, Hover tooltips ✅. 43 tests passing. `docker compose up` single-command deploy.

---

## The honest rough edges (this is the interesting part)

A polished "it worked first time" story would be less useful than the truth, which is more
instructive about where autonomous agents struggle:

- **The frontend subagent timed out — twice.** The interactive HTML is one large (~540-line) file,
  and the delegated subagent ran out of its execution budget trying to write it incrementally —
  **both attempts produced essentially empty files** (5 bytes). The orchestrator recognised the
  failure, stopped delegating it, and **wrote the frontend itself in one direct pass.** This is a
  real, repeatable failure mode: *large single-file outputs can fail silently when a model's output
  budget is constrained* — and you only catch it because something downstream is verified, not
  because anything threw an error.
- **The drag-to-zoom looked broken at first.** On the first Playwright pass the selection rectangle
  didn't appear and the date range didn't change. The agent debugged its own canvas code — chased
  high-DPI `devicePixelRatio` scaling and event-binding theories — and the actual fix was mundane:
  the **canvas wasn't scrolled into view**, so the synthetic drag missed it. Once scrolled, the
  drag worked (dates changed to `2018-05-31 → 2021-11-01`). A good reminder that "the code is wrong"
  is often "the test harness is wrong."
- **A missing dependency.** During review the orchestrator noticed the `api-and-tests` subagent had
  omitted `matplotlib` from `requirements.txt` and added it back — the kind of integration gap that
  appears when parallel agents each see only their slice.

All three are written up in the project [`README.md`](README.md)'s AI-usage note as well.

---

## The result — a genuinely functional app in one pass

The app runs at `http://localhost:8347` (here, `blade.lan:8347`). It is, for a single-prompt build,
remarkably complete: a full country selector, editable date range, a hand-rolled interactive canvas
chart (no chart library), live hover tooltips, and an enriched snapshot table.

### Full view — five countries, hover tooltip, and a live drag-selection

![The running app: all five countries, a hover tooltip reading Aug 30 2021 rates, and a blue drag-selection box over 2022–2024](documentation/app-tooltip-and-drag.png)

*The default view (2015→present) for US, XM, GB, JP, CH. The crosshair tooltip reads off every
country's rate at the hovered date (Aug 30 2021: US 0.13%, XM 0.00%, GB 0.10%, JP −0.10%, CH
−0.75%), and the blue box is a live click-drag selection over 2022–24 that re-ranges the chart on
release. Below, the enriched "Latest Rates Summary" with change-in-bps and the source institution.*

### Date-range + country filtering — the long history

![The app filtered to US and Switzerland only, 1970–2001, with the date picker open](documentation/app-history-two-countries.png)

*Filtering to just US and Switzerland over 1970→2001 surfaces the US ~22% Volcker-era peak. Both the
date inputs and the country chips drive the query; the chart and the summary table follow.*

### The interactive chart, by itself

![Default 2015–2026 chart with all five step-function rate lines](documentation/app-default-view.png)
![Same chart with a hover tooltip reading Sep 22 2024 rates](documentation/app-tooltip-2024.png)

*Step-function lines (correct for policy rates, which jump discretely at meetings), with the
crosshair tooltip reading off Sep 22 2024 (US 4.88%, XM 3.50%, GB 5.00%, JP 0.25%, CH 1.25%).*

---

## What it cost

The entire build — planning, three subagents, the orchestrator writing the frontend, Docker, and
Playwright verification — was one OpenRouter session:

![OpenRouter activity: $15.2 spend, 216 requests, 10.1M tokens, dominated by Claude Opus 4.6 and Sonnet 4.6](documentation/openrouter-cost.png)

| Metric | Total | Breakdown |
|--------|-------|-----------|
| **Spend** | **$15.20** | Claude Opus 4.6 $10.66 · Claude Sonnet 4.6 $4.38 · GPT-5.5 $0.11 · others $0.05 |
| **Requests** | **216** | Sonnet 4.6 107 · Opus 4.6 89 · GPT-5 Mini 9 · others 11 |
| **Tokens** | **10.1M** | Opus 4.6 6.63M · Sonnet 4.6 3.18M · GPT-5 Mini 245K · others 46K |

The shape is exactly what the orchestration implies: **Opus 4.6 as the orchestrator** does the
fewest-but-heaviest calls (the planning, the review, and ultimately writing the frontend itself),
while **Sonnet 4.6 as the subagents** does the most calls (the parallel implementation). A complete,
deployed, verified web application for **~$15 and about 25 minutes**, start to finish.

---

## Takeaways

- **A single good prompt can yield a deployed, verified web app** — not a toy. The biggest lever was
  insisting the agent *deploy and verify itself with a real browser*, which is what turned "it
  compiled" into "the drag actually moves the date range."
- **Verification is where autonomy pays off and where it's fragile.** Every genuine bug here
  (silent empty frontend, broken-looking drag, missing dependency) was caught by *checking the
  running result*, never by the code erroring. An agent that only writes code and declares success
  would have shipped all three.
- **Model orchestration is real and cheap.** A strong orchestrator + cheaper parallel workers, mixed
  through one router, produced this for the price of a sandwich.

### Honest caveats

- This repo was **not authored by me** — it is OpenClaw's output, imported verbatim. My contribution
  was the experiment design and the prompt (the prompt itself was drafted with Claude in a separate
  session). It is included as a *demonstration of agentic tooling*, clearly labelled as such.
- It is a single-pass build. The agent's own "what I'd improve with more time" list is sensible:
  cache the parsed data instead of re-parsing 466MB on every startup, downsample the series sent to
  the browser, add HTTP-level endpoint tests, and add CI.

---

## Appendix — the raw record

Everything is preserved so the experiment is auditable:

- **[`documentation/openclaw-response.md`](documentation/openclaw-response.md)** — the complete
  transcript: my setup messages, the exercise brief, the single build prompt, and every one of
  OpenClaw's responses (including the internal subagent completion events and timing/token stats).
- **[`PLAN.md`](PLAN.md)** — the build plan the agent wrote for itself.
- **[`verify_final.py`](verify_final.py)** — the Playwright verification script it used to drive the
  browser and screenshot the interactions.
- **Terminal captures** — the build as it happened in the OpenClaw console:
  [build plan + subagent log](documentation/terminal-build-plan.png), and the scrolling transcript
  in reading order:
  [1](documentation/transcript-1.png) ·
  [2](documentation/transcript-2.png) ·
  [3](documentation/transcript-3.png) ·
  [4](documentation/transcript-4.png) ·
  [5](documentation/transcript-5.png).
