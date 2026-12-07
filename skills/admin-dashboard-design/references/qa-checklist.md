# Admin QA checklist

Run this in a browser before release. A screenshot of `ready` in one theme is not acceptance. Check the widget you changed and every screen that shares its shell, URL state, or audit path.

Record the build, the operator role, and the viewport for each failure.

## 1. Visual

1. Dark theme is the default on a fresh profile. The light toggle flips semantic variables and survives reload.
2. No marketing hero, glowing orb, mesh gradient, or card nested inside a card.
3. Statuses show a word plus an icon. Color is redundant.
4. Numbers use `tabular-nums`. Columns of numbers align. Currency, unit, and time zone are visible.
5. KPI cards show value, delta with direction, sparkline (dashed if partial), drill-down, and a definition tooltip.
6. Skeletons match the ready layout. The pagination footer does not jump in when the count arrives.
7. No `Lorem`, `TODO`, sample identity, or unexplained `$0.00` in a production build.

## 2. Interaction

1. Press `/` outside a field. Focus lands in search. Type a query. The URL updates and the table filters.
2. Change a filter, sort, page, and time range. Copy the URL, open it in a new tab, and confirm the same view.
3. Use the browser Back button. The previous filter set and page return.
4. Open a row. The detail drawer enters from the right. Table scroll position and filters stay. The record id is in the URL. Reload restores the drawer.
5. Press `Esc`. A dialog closes first. With no dialog, the drawer closes and focus returns to the row.
6. Refresh, create, and export sit on the right of the control row and remain reachable on one line at 1440px.
7. "View as table" shows the same series as the SVG, including a partial bucket marked partial.
8. Trigger retry on a failed widget. The last good rows stay. A failed confirm keeps the typed reason.

## 3. Business completeness

1. The screen's decision is possible from this UI (approve, investigate, retry, export), or the missing permission is explicit.
2. Every KPI names its comparison window, target or threshold, formula, and as-of time.
3. `empty` and `filtered_out` are different. Clearing filters from `filtered_out` shows rows when the unfiltered range has any.
4. An open time bucket is labeled partial and drawn dashed. It is not averaged into a closed period silently.
5. A stale payload shows its age and still supports drill-down. Refresh replaces it.
6. `not_configured` tells the operator what to connect. It does not render a zero.
7. Drill-down from a KPI opens the table with the same range and filters that produced the number.

## 4. Security and audit

1. A mutating action opens a `<dialog>`, names the target, and requires a reason. Irreversible actions also require the resource name or `DELETE` before the button enables.
2. Commit writes `actor`, `ts`, `action`, `target`, `reason`, `before_json`, `after_json`, and `idem_key` in the same transaction as the change.
3. Force the audit insert to fail. The mutation rolls back. The operator sees an error, not a success.
4. Replaying the same `idem_key` does not double-apply or write a second audit row.
5. A role without access gets `no_permission` and no values. A reveal of a masked identifier writes an audit row.
6. The URL contains no token, secret, or identifier that is not already on screen.
7. Export a CSV that includes a cell starting with `=`, `+`, `-`, and `@`. Open it in a spreadsheet and confirm the cell is text. The file contains only columns this role can see.

## 5. Responsive

At **1440px** and at **390px**, in **dark** and in **light**:

1. The document does not scroll horizontally. A wide table scrolls inside its own region.
2. The control row stays in order: search, filters, then refresh, create, export. Wrapped rows do not overlap.
3. Sticky table headers remain visible while the body scrolls. The pagination footer stays reachable.
4. The drawer fits the viewport, traps nothing it should not, and the row underneath remains the same record.
5. Dialogs fit the viewport. The confirm button is visible without horizontal scroll.
6. Hit targets in the control row and pagination are usable at 390px. Text does not overflow its cell without a title or wrap.

## 6. Accessibility

1. Run `axe-core` on the shell, the table, the open drawer, and an open confirm dialog, in both themes.
2. Fix every serious and critical violation. Keyboard users can reach search, filters, row actions, drawer fields, and dialog buttons.
3. Focus is visible. `Esc` and `/` behave as specified and do not fire while typing in a field.
4. The SVG chart has an accessible name. The table view is in the accessibility tree when shown.
5. Status is not conveyed by color alone. Delta direction is text.
6. Loading skeletons expose an accessible busy or loading state. Errors are announced.
7. Dialog focus moves into the dialog on open and back to the invoking control on close.

## 7. Bundle budget

1. Measure the admin route's script, gzipped, including its framework and chart code and excluding shared bytes already counted on the entry the operator loaded.
2. The route is **at or under 120 KB gzip**.
3. If a chart library would push the route over the budget, replace it with the custom SVG and the table toggle.
4. Record the measured size next to the sign-off. A route over budget does not ship on the promise of a later split.
