# Industry and UX/UI research (on demand)

Stage 2 of [product-delivery](../workflows/product-delivery.md), for substantial design work only.
Purpose: a few reusable principles that inform the UX and UI, from a small number of good sources.

## First, reuse
`D research find --category [product category]` lists what this project already researched, each
`current` or `REVIEW DUE` (past its review date, about 90 days by default; `delivery.research_review_days`
in the runtime `config.json`). Current findings are reused as they are. Research only what is missing
or due; never research the same category before every design task. Nothing here schedules or monitors
research.

## Research
- Scope it to the delivery's requirements: competitor products in the category, established UX
  patterns, industry conventions, accessibility practice (WCAG 2.2), navigation, forms, common journeys,
  responsive patterns. Only the topics the UX and UI stages will use.
- Prefer few, primary, current sources: standards, platform guidelines, well-known pattern libraries,
  the competitors the user named. Public web only (WebSearch, WebFetch), and never send the project's
  or client's names, content or paths in a query.
- Extract principles ("pricing pages put the plan comparison above the fold"), not designs. Never copy
  a competitor's layout, copy, imagery, icons or other protected assets.

## Record
One line per finding:

```
D research add --category saas-pricing --source "https://..." --finding "Plan comparison above the fold; one primary CTA per plan" --limitation "B2C examples only"
```

It is kept as a learning candidate of kind `research` with the source, the research date and a review
date, so the project's knowledge engine indexes it (`K context` finds it once verified). The stage's
output is a short `research.md` in the work folder: per finding the source, date, category, finding,
limitations and review date, and which requirement or screen it informs. Record it with `D record DID
research --file [work]/research.md`.

## Acceptance criteria
- Each finding names its source, date, category, limitations and review date.
- Findings are principles linked to requirements; nothing copied from a competitor.
- No category was researched again while its findings were current.

## Stop conditions
- No network or no relevant source: say so; the UX stage continues from established patterns, labelled
  as such.
- Research would need a login, a paid source or the client's private material: ask the user.
