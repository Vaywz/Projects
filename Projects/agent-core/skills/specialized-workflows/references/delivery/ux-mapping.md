# UX mapping and wireframes

Stage 3 of [product-delivery](../workflows/product-delivery.md); the `ux-ui` playbook has the general
steps (tokens, states, accessibility checks). Purpose: the structure and behaviour of the product,
traced to the approved requirements, before visual design.

## Adapt the depth
Produce only what the delivery needs. A new feature: the affected flow, its screens and their states. A
full product: personas (only when users differ in goals), journeys, information architecture,
navigation map, screen relationships, flows, wireframes, interaction, error, empty and loading states,
accessibility considerations. A small interface change needs none of this.

## Existing products
For a substantial redesign, optionally reconstruct the current UX first (screens, navigation, flows as
they work today) from the code, screenshots and the running product the user allows. Mark each
existing decision as "evidence it was intended" (a requirement, a decision record, the user's words)
or "no evidence"; never assume a current design is intentional without it.

## Every important screen
| Question | Answer in the map |
|---|---|
| Which user questions does it answer? | the requirement ids |
| Which actions does it support? | the actions, each to a requirement |
| Where does the user come from, and go next? | the incoming and outgoing links |
| What information does it need? | the data, and where it comes from |
| What happens when something fails? | the error, empty and loading states |

## Output
`ux.md` (and wireframes as SVG, HTML or image files) in the work folder, or a Penpot board when the
user named a Penpot file (penpot playbook). Record with `D record DID ux --file ... --covers R1,R2`
(the requirements it serves, so a later change to another requirement does not invalidate it). Add
`--origin penpot:design-to-code|code-to-design` when it came from Penpot.

## Approval
When the delivery has `ux-approval`: show the version and its sha256 prefix, then record the user's go
(product-delivery, "Approvals"). Approve journeys, navigation, screen relationships and behaviour, not
every detail.

## Acceptance criteria
- Every screen in scope traces to requirement ids and states where users come from and go next.
- Error, empty and loading states are defined for each screen that loads or submits data.
- Assumed existing behaviour is labelled; nothing outside the approved requirements is added.
