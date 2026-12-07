# Widgets, states, and formatting

Each widget is a mini-app. It owns its fetch, its state, and its explanation. A page-level spinner is not a substitute. Skeleton geometry matches the ready widget so the shell does not move.

## Nine states

Set exactly one primary state. `stale` and `partial_period` may annotate `ready`; they do not replace it. Never render `0` for a state that is not a real zero.

| State | When | What the operator sees | Do not |
| --- | --- | --- | --- |
| `loading` | First fetch, no successful payload yet | A skeleton with the same width, height, and column tracks as `ready`. Announce "Loading" to assistive tech. | Swap in a lone spinner, a blank box, or a skeleton taller than the settled widget. |
| `not_configured` | The source, credential, or metric definition is missing | Name what is missing and the single configure action. | Draw an empty chart or a zero KPI. There is no measurement yet. |
| `empty` | The source is configured and the unfiltered range has zero rows | Say what would appear here and the range you queried. Offer the create action only if this role can create. | Say "No results" when filters are the reason. That is `filtered_out`. |
| `filtered_out` | Rows exist, but the current query, filters, or range exclude all of them | Restate the active filters and offer one action that clears them. Keep the filter controls visible. | Reset filters automatically or pretend the dataset is empty. |
| `partial_period` | The latest time bucket is still open (today, this hour) | Plot the closed buckets as a solid stroke. Plot the open bucket as a **dashed** stroke and label it "Partial". KPIs name the cutoff time. | Extrapolate the open bucket to a full period or mix it into a solid total without a label. |
| `stale` | Last success is older than the metric's freshness budget | Keep the last payload. Show the age ("Updated 14 min ago") and a refresh control. Style the widget as stale, still readable. | Blank the widget or show the old number as if it were live. |
| `error` | The fetch or mutation failed | Keep the last good payload if one exists. Show a plain-language message, a correlation id when the API returns one, and a retry control. | Replace the whole page, wipe a typed reason, or retry forever without an operator action. |
| `no_permission` | The role cannot read this widget or record | Name the missing capability in product language ("Billing access required"). Hide values. | Show disabled fake numbers, or leak whether a specific hidden record exists beyond what policy allows. |
| `ready` | A fresh, permitted payload is in hand | Values with comparison, target or threshold, definition, and freshness. Actions for this role only. | Omit the unit, the time zone, or the as-of time. |

State copy is a sentence, not a code name. Operators never see `filtered_out` as a label.

### Partial series

```svg
<svg viewBox="0 0 120 32" role="img" aria-label="Orders, last 7 days. Today is partial.">
  <polyline fill="none" stroke="var(--fg)" stroke-width="1.5"
            points="0,20 20,18 40,14 60,16 80,10" />
  <polyline fill="none" stroke="var(--muted)" stroke-width="1.5"
            stroke-dasharray="3 3" points="80,10 100,12" />
</svg>
```

The dashed segment is the only open bucket. The "View as table" control lists that bucket with `partial: yes`.

### Chart toggle

The graphic and the table are the same data. The toggle is a button, not a link to a second page.

```html
<div data-widget="orders">
  <button type="button" aria-pressed="false">View as table</button>
  <svg role="img" aria-labelledby="orders-title">...</svg>
  <table hidden>
    <caption id="orders-title">Orders by day</caption>
    ...
  </table>
</div>
```

## KPI cards

A KPI card contains, in this order:

1. **Title.** The metric name in words the operator uses ("Net revenue"). No icon-only titles.
2. **Primary value.** `tabular-nums`, explicit unit, formatted per the rules below. Null is an em dash (`—`), not `0`.
3. **Delta and direction.** Comparison window written out ("vs previous 7 days"). Store `higher_is_better`, `lower_is_better`, or `neutral`. Color follows that semantic, and the words "up" or "down" (or an arrow with that text) are present. Rising error rate is bad even though the arrow points up.
4. **Target or threshold.** Draw the target in the tooltip and, when space allows, as a tick on the sparkline. State pass/fail in text when a threshold gates action.
5. **Mini sparkline.** The same series as the value, including a dashed partial point. Decorative sparklines with no scale are omitted rather than invented.
6. **Drill-down.** A real link or button to the filtered table that explains the number. The destination URL carries the same range and filters.
7. **Definition tooltip.** Formula, numerator, denominator, filters already applied, and the grain ("one row per settled payment"). The tooltip is also available on keyboard focus.

```html
<article aria-labelledby="kpi-rev">
  <h3 id="kpi-rev">Net revenue</h3>
  <p class="kpi-value">$12,480.00</p>
  <p>Up 4.2% vs previous 7 days</p>
  <a href="?metric=net_revenue&range=7d">View payments</a>
  <button type="button" aria-describedby="kpi-rev-def">Definition</button>
  <p id="kpi-rev-def" role="tooltip">
    Settled charges minus refunds, USD, operator timezone. Target $12,000 / 7 days.
    Updated 2 min ago.
  </p>
</article>
```

```css
.kpi-value { font-variant-numeric: tabular-nums; }
```

If the definition is unknown, the card is `not_configured`, not `ready` with a guessed formula.

## Formatting

Format on display. Keep transport values typed (integer minor units, ISO-8601 instants, ratios as decimals).

### Counts and measurements

- Group digits for the operator locale. Keep `tabular-nums` on every column of numbers.
- Fix fraction digits per metric (latency in ms as an integer, a rate as one decimal). Do not dump raw floats.
- Compact notation (`12.4k`) is allowed only inside a tight KPI, and the tooltip or `title` shows the full value.
- A real zero is `0`. Unknown, `loading`, and `no_permission` are not zero.

### Currency

- Persist integer minor units. Format at the edge.
- Show the currency explicitly (`$12,480.00` or `USD 12,480.00`). Do not rely on a `$` that might be CAD.
- Use the currency's minor-unit scale. Do not add cents to a zero-decimal currency.
- Never compute money in binary floating point in the UI. Sum in integers, then format.
- A negative amount uses a minus sign and an accessible label ("minus"), not red alone.

### Percents

- State the basis in the definition: a ratio (`12.4%` of invoices) or a percentage-point change (`up 1.2 pp`).
- Do not label a point change as a percent change.
- Default to one fraction digit unless the metric spec says otherwise.
- Divide by zero is `not_configured` or `empty`, not `Infinity` and not `0%`.

### Dates, times, and zones

- Store instants as UTC. Display them in the **operator time zone**, with the zone abbreviation and offset visible on the range control (`CET, UTC+1`).
- "Today" and other calendar buckets use the operator's civil day, not the server's UTC date.
- Absolute and relative together when the age matters: `2 Dec 2026, 14:10 (4 min ago)`.
- Ranges are inclusive of the start and exclusive of the end, and the control says so in the definition tooltip when the grain is ambiguous.
- The open bucket is `partial_period`. Do not roll it into a closed comparison window without labeling the cutoff.
- Durations use explicit units (`3 min 10 s`), not a bare decimal of hours.

### Tables of numbers

Right-align numeric columns. Left-align text. Keep header names the same as the KPI titles they drill into. The pagination footer reports `start–end of total` once `ready`, and a skeleton of that same width while `loading`.
