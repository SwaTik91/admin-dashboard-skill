# Admin anti-patterns

P0 blocks release. P1 blocks design approval and is fixed before the screen is called done. "We will clean it up later" is how these ship.

## P0

| Anti-pattern | What it looks like | Required instead |
| --- | --- | --- |
| Marketing hero | Full-bleed headline, illustration, slogan, or welcome banner above the work | The first viewport is the control row plus the data that feeds the decision. |
| Color without a text status | A red dot, a green cell, or a colored pill with no word | Visible label plus icon, color redundant. |
| Horizontal page scroll | The document scrolls sideways at 1440px or 390px | Wrap the control row. Scroll only inside a region that is explicitly a wide table, with a sticky first column if columns cannot fit. |
| Table without a bounded page | One request returns every row, or the footer is "load more" with no position | Paginate. Put page, page size, and sort in the URL. |
| View state only in memory | Refresh or a shared link drops filters, range, or the open record | The URL is the view. |
| Dangerous action, one click | Delete, refund, role change, or send with no confirm, or confirm with no reason | `<dialog>` states the target and requires a reason. Irreversible actions also require typing the resource name or `DELETE`. |
| Audit swallowed | The mutation commits when the audit insert fails, or the audit write is a best-effort call after commit | Same transaction. Audit failure rolls the mutation back. |
| Unreplaced placeholders | `Lorem`, `TODO`, `foo@example.com`, `$0.00` sample KPIs, or "Acme" data presented as live | Real copy, real empty states, or `not_configured`. Sample data is labeled sample and is off in production builds. |
| CSV formula injection | An export writes cells starting with `=`, `+`, `-`, `@`, tab, or CR straight through | Prefix those cells with a single quote. Export only columns this role can see. |

## P1

| Anti-pattern | What it looks like | Required instead |
| --- | --- | --- |
| AI-slop chrome | Mesh gradients, glowing orbs, neon borders, glassmorphism stacks, decorative blur | Flat semantic colors, hairline borders, no decoration that is not data. |
| Nested cards | A card inside a card inside a panel, each with its own shadow | One surface. Rows, not cards. Separate regions with borders and spacing. |
| Light-only or hex-in-component | No dark default, or a widget hard-codes `#fff` / `#111` | Dark default, light override, semantic variables only. |
| Up equals good | A green "up" on error rate, latency, or cost | `higher_is_better` / `lower_is_better` / `neutral`, plus the words "up" or "down". |
| Naked number | A KPI with no comparison, target, definition, or as-of time | All four kinds of context. See `widgets-and-states.md`. |
| Chart library by default | A heavy chart dependency for a single line | Custom SVG plus "View as table". A library is allowed only when the route stays within 120 KB gzip. |
| Solid stroke on an open bucket | Today's partial point drawn like a closed day | Dashed segment and a "Partial" label. |
| Skeleton that jumps | Spinner, then a taller card, then a moved button | Skeleton matches ready geometry. Pagination footer height is reserved. |
| Drawer that resets the list | Opening a record clears filters, page, or scroll | Right-side drawer. Only the record id is added to the URL. |
| Custom modal div | A hand-rolled overlay with no focus trap | Native `<dialog>` via `showModal()`. |
| Error that destroys work | Failed save clears the table and the typed reason | Keep last good data. Leave the dialog open. Offer retry. |
| Permission as a disabled fake | Greyed numbers that are not the real values | `no_permission` copy and hidden values. |
| Secret in the URL | Tokens, session ids, or unmasked identifiers that are not already on screen | Opaque record ids that are already visible. Theme and tokens stay out of the query string. |
| Unaudited reveal | A "show email" control with no audit row | Reveal is a mutation with actor, target, and timestamp. |

## Rationalizations that still fail review

| Excuse | Why it fails |
| --- | --- |
| "It's only a temporary hero so the page isn't blank." | Blank is `loading` or `empty`. A hero is not a state. |
| "The audit log is async and almost never fails." | Almost never is not fail-closed. The transaction is the requirement. |
| "Color is enough; operators know red means failed." | Color-blind operators and grayscale exports do not. |
| "We'll add the URL state when we add sharing." | Refresh is sharing with your future self. It is in the first slice. |
| "The placeholder makes the layout easier to judge." | Judge with skeleton and empty. Placeholders get shipped. |
| "Confirm is extra friction on a power-user tool." | The reason is the audit. Friction on irreversible actions is the design. |
