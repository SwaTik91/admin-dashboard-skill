---
name: admin-dashboard-design
description: Use when designing, planning, building, or reviewing web admin panels, back-office workbenches, or operational/analytical dashboards (layout, KPI context, dense tables, detail drawers, safety/audit, anti-slop visuals, and browser QA).
license: MIT
metadata:
  author: Sharon Shalmiev and Miya
  homepage: https://shalmievsharon.ru
  page: https://ai.sharon-service.store/skills/admin-dashboard
  repository: https://github.com/SwaTik91/admin-dashboard-skill
  version: "1.0.0"
---

# Admin dashboard design

Build back-office screens an operator can scan, trust, and act on. The screen is a decision surface. Chrome that does not change a decision does not ship.

Use this skill for admin panels, operational workbenches, and analytical dashboards. Do not use it for marketing sites, docs, or consumer empty-states that exist to persuade.

Read the matching file in `references/` before implementing widgets, rejecting a design, or signing off a release. The rules below are the contract; the references are the spec.

## Core Principles

1. **Decisions first.** Name the decision the screen supports (approve, investigate, retry, export) before choosing layout or chart type. If a block does not feed that decision, remove it.
2. **Overview, then zoom and filter, then details on demand.** Open on a scannable summary. Filters and zoom narrow the set. The full record opens only when the operator asks.
3. **Every number carries context.** Render values with `font-variant-numeric: tabular-nums`. Pair each value with a comparison, a target or threshold, a one-line definition, and a freshness timestamp. A bare number is unfinished.
4. **Each widget is its own mini-app.** A widget implements all nine states in `references/widgets-and-states.md`: `loading`, `not_configured`, `empty`, `filtered_out`, `partial_period`, `stale`, `error`, `no_permission`, `ready`. Do not borrow a neighboring widget's state.
5. **The URL is the view.** Query, filters, sort, page, page size, time range, and the open record id live in the URL. Refresh, share, and back restore the same pixels. Theme stays in a local preference.
6. **Fixed shell, zero layout shift.** Sidebar, top bar, control row, and pagination footer reserve their height before data arrives. Skeletons match the ready geometry. Loading never moves a control the operator was about to hit.

## Visual and Anti-Slop Rules

Admin UI is dense and quiet. Reject marketing heroes, glowing orbs, mesh gradients, glass stacks, and nested card-in-card. One page background, one surface, hairline borders. Rows are rows, not cards inside cards.

- **Dark is the default.** Set `color-scheme: dark` on the shell. Offer a light theme that flips the same semantic variables (`--bg`, `--surface`, `--fg`, `--muted`, `--border`, `--accent`, `--ok`, `--warning`, `--danger`). Components consume variables only. No raw hex in a widget.
- **Status is text plus a redundant color and icon.** "Failed" is a word. Color alone is not a status.
- **Charts stay lightweight.** Draw series as custom SVG with a title, unit, and axis. Ship a "View as table" toggle that exposes the same series in a semantic `<table>`. Incomplete buckets use a dashed stroke (see `partial_period`).
- **Confirms use the platform.** Destructive and mutating confirms are a native `<dialog>` opened with `showModal()`, so focus trap and dismiss behavior come from the browser.

Full reject list: `references/anti-patterns.md`.

## Operator Ergonomics

The top control row is one baseline. **Left:** search (shortcut `/`) and filters. **Right:** refresh, then create, then export. Same control height, same gap. On a narrow viewport the row wraps in that order and the page itself does not scroll sideways.

Tables are dense and scannable: compact row height, aligned columns, a sticky header, and a pagination footer with a reserved height. Unbounded "load everything" tables do not ship. Sort and page live in the URL.

A row opens a **detail drawer from the right**. Opening it writes the record id into the URL and does not reset query, filters, sort, page, or the table's `scrollTop`. Closing it removes only that id.

Keyboard, when focus is not in an input, textarea, or contenteditable:

- `/` moves focus to search.
- `Esc` closes the topmost `<dialog>`, otherwise closes the drawer and restores focus to the invoking row.

## Safety, Audit, and Recovery

Mutations that change or destroy operator data ask in a `<dialog>`: what will happen, to which target, and a required reason. Irreversible actions also require typing the resource name (or `DELETE`) before the commit button enables.

Write the audit row in the **same transaction** as the mutation. If the audit insert fails, roll the mutation back. Fail closed. Never log-and-continue.

| Field | Meaning |
| --- | --- |
| `actor` | Authenticated operator id, not a display name |
| `ts` | Event instant, UTC |
| `action` | Stable verb (`refund`, `role.grant`) |
| `target` | Type and id of the affected record |
| `reason` | Text the operator entered |
| `before_json` | Snapshot before the change, or `null` on create |
| `after_json` | Snapshot after the change, or `null` on delete |
| `idem_key` | Client key, unique on the server |

Replay of an `idem_key` returns the original result and does not append a second audit row.

Errors are recoverable. Keep the last good payload on screen, show the failure inline with retry, and leave the dialog open with the reason intact when a commit fails. Do not clear the table to an error illustration.

Privacy and export:

- Show the minimum columns the role needs. Mask direct identifiers until an explicit reveal, and audit that reveal.
- Do not put tokens, secrets, or raw identifiers that are not already on screen into the URL.
- CSV export uses the same columns the operator can see. Protect against formula injection: prefix any cell that starts with `=`, `+`, `-`, `@`, a tab, or a carriage return with a single quote so a spreadsheet does not execute it.

## Browser QA Gate

Do not call the screen done until it has been exercised in a browser, not only screenshotted:

- **1440px and 390px.** No horizontal page scroll at either width.
- **Dark and light.** Both themes use the semantic variables and remain readable.
- **Interaction.** Search, filters, sort, pagination, drawer, and confirm dialogs round-trip through the URL. `/` and `Esc` work.
- **States.** Trigger `loading`, `empty`, `filtered_out`, `error` (retry keeps last good data), and `no_permission` on the widget you touched.
- **Accessibility.** Run `axe-core` on the shell, the table, the open drawer, and a modal dialog. Fix serious and critical violations before review.

The release checklist is `references/qa-checklist.md`. The admin route script stays within **120 KB gzip**.

## References

| File | Read it when |
| --- | --- |
| `references/widgets-and-states.md` | Building a widget, KPI, chart, or formatter |
| `references/anti-patterns.md` | Reviewing a screen or tempted to add chrome |
| `references/qa-checklist.md` | Signing off before release |

---

Developed by Sharon Shalmiev and Miya, https://shalmievsharon.ru. MIT License.
