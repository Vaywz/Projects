# Brand system in UI design

Part of stage 5 (ui) of [product-delivery](../workflows/product-delivery.md). Purpose: UI decisions that
follow the client's real brand, with verified rules kept apart from conventions you inferred.

## Sources, in order of authority
1. Brand guidelines the user approved (a brandbook, design-system documentation).
2. Design tokens, CSS variables, the Tailwind configuration, the component library in the project.
3. Existing design files (a Penpot file the user named) and project assets.
4. Approved website visual references the user supplied.

Read only sources the user authorised. `workflows.py tokens FILE` lists tokens; `tokens-diff` compares
two sets; `contrast` checks colour pairs.

## Brand rules file (`brand.md` in the work folder)

```
BRAND: color.primary | #0B5FFF | verified | tailwind.config.js theme.colors.primary
BRAND: font.heading | Inter 600 | verified | brandbook p.12
BRAND: radius.card | 12px | approved | user: "cards stay at 12px"
BRAND: spacing.section | 96px desktop / 48px mobile | inferred | seen on index and pricing pages
```

`verified` names its source, `approved` names the user's approval, `inferred` is a convention seen in
the project and never presented as the brand's rule. Cover what the UI needs: palette, typography,
spacing, radii, components, icons, imagery, layout rules and accessibility constraints (contrast
minimums, focus styles, target sizes). `D validate brand FILE` checks it; record it with the UI:
`D record DID ui --file [work]/ui.md --brand [work]/brand.md --covers ...`.

## Boundaries
- A brand belongs to its project. Never copy a client's brand, assets or tokens into another project,
  the plugin, a core proposal or an example.
- Brand rules worth keeping become project knowledge through a learning candidate of kind `brand` and a
  `managing-skills` review (a project skill or reference), never the AgentCore core.
- Fonts, images and icons are used only where the project has the right to them.

## Acceptance criteria
- Every colour, type and spacing value in the UI comes from a verified or approved rule, or is listed as
  a new decision for the UI approval.
- Inferred conventions are labelled; text/background pairs meet the contrast the rules require.
