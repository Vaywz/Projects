---
name: visual-qa
title: Visual QA
summary: optional visual verification of a built UI against screenshots, a design reference or design tokens
triggers: visual qa, visual check, visual verification, visual regression, screenshot, screenshots, pixel, pixel perfect, compare with design, matches the design, match the design, looks wrong, misaligned, alignment, overflow, clipping, clipped, spacing issue, layout shift
stacks: react, vue-inertia, wordpress
min_mode: standard
---

# Visual QA

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
The request asks whether the UI looks right: against a design, a screenshot, tokens, or visible
defects (overflow, clipping, misalignment).

## Preconditions
- At least one evidence source is available and authorised. In order of preference:
  1. screenshots the user supplied or the project already keeps;
  2. Penpot exports of the named frames (penpot.md, export only);
  3. the project's existing Playwright configuration, only when the user asked for browser tests or
     the approved task requires them (a run that submits or changes anything follows
     `../qa/runtime-qa.md`: verified isolation first);
  4. in a normal session, browser tools that are already available and that the user allows.
- Nothing is installed: no browsers, no Playwright, no screenshot packages. If no source is
  available, say so in one line and check what code and tokens can show.
- The viewports to check are named (the project's breakpoints, or the request's).

## Tools
Read (it shows PNG and JPEG images); `workflows.py tokens-diff` and `contrast`; the project's
existing Playwright command when allowed; Penpot `export_shape` through penpot.md.

## Steps
1. Collect the evidence into the session's `artifacts/[ID]/` and write `manifest.md` there, one row per
   file: file, source (user / project / penpot-export / playwright), screen or frame, viewport,
   captured when. Never into the project.
2. Compare per viewport: layout and alignment, spacing, typography (family, size, weight, line
   height), colours, component consistency, overflow and clipping, visible accessibility problems
   (contrast, focus visibility, text size, target size).
3. Compare tokens with `workflows.py tokens-diff [design tokens] [code tokens]` where both exist.
4. Classify every finding:
   - EVIDENCE: a measurable difference from the reference, a token, a stated tolerance or a rule
     (WCAG), with its location and the artifact that shows it;
   - PREFERENCE: a subjective judgement. Listed separately; never a defect, never a failed criterion.
5. One review per evidence state. A second review needs new evidence (a change, a new export).

In a product delivery, the viewports come from the delivery's compatibility matrix (`D matrix`), the
smallest one the approved requirements need; record `real-device`, `real-browser` or `simulated` for
each capture: a simulated viewport is never reported as a physical device. Register each capture with
`D evidence add` (`../delivery/qa-evidence.md`).

## Acceptance criteria (template)
- At [viewports], [screens] show no horizontal overflow or clipped text in [components].
- Spacing, typography and colours of [components] match [tokens]: `tokens-diff` reports no
  difference for [token names].
- Layout of [screen] matches [reference artifact] within [tolerance, e.g. 4 px].
- Text/background pairs in [scope] meet [4.5:1]: `contrast` passes.
- Every reported finding is EVIDENCE with an artifact; preferences are listed separately.

## Verification
- Registered checks: `workflows.py tokens-diff A B`; `workflows.py contrast FG BG --min 4.5`; the
  project's Playwright command only when the task requires it.
- The Judge reads the manifest and the images listed in the review package's Artifacts section, and
  judges only measurable differences. A missing artifact for a visual criterion is BLOCKED.

## Stop conditions
- No reference and no spec: report visible defects only; "matches the design" cannot be checked.
- A tool is unavailable or a permission is denied: say so once and continue with what remains;
  never try the same capture through another tool.
- The same capture fails twice: stop and report.

## Rollback
Read-only: nothing to undo. Artifacts stay in the runtime session folder.
