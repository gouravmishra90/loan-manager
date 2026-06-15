# Design Document: Portfolio Chart Integration

## Overview

This design implements a client-side portfolio growth chart as a new JavaScript UI module (`portfolio_chart.js`) that integrates into the existing Borrower Portfolio page. The chart visualizes portfolio value over time using data from the existing `/borrowers/{id}/monthly-projection` API endpoint, with annotated loan event markers for disbursements and repayments.

**Key Design Decisions:**
- **Chart.js** selected as the charting library (CDN-loaded, no build step required)
- Pure data transformation functions separated from rendering for testability
- Chart module follows the same render-function pattern as `monthly_report.js`
- Indian currency formatting reuses the existing `formatCurrency` utility from `src/js/utils/formatters.js`
- Role-based access check performed before any API call or DOM creation
- Chart.js annotation plugin used for event markers (loaded via CDN alongside core library)

## Architecture

```mermaid
flowchart TD
    A[Borrower Portfolio Page loads] --> B{User role check}
    B -->|PORTFOLIO_MANAGER or ADMIN| C[renderPortfolioChart]
    B -->|Other roles| Z[Skip chart rendering]
    C --> D[Show loading indicator]
    D --> E[getMonthlyProjection API call]
    E -->|Error| F[Display error message]
    E -->|Empty data| G[Display no-data message]
    E -->|Success| H[transformProjectionData]
    H --> I[buildChartConfig]
    I --> J[Chart.js renders canvas]
    J --> K[Chart with line + event markers + annotations]
```

The module follows a pipeline of pure data transformation functions feeding into Chart.js configuration:

1. **Access Gate** — Role check before any work
2. **Data Layer** — Fetch via existing API client
3. **Transform Layer** — Pure functions converting API response to chart-ready structures
4. **Render Layer** — Chart.js initialization with computed configuration

## Charting Library Selection: Chart.js

**Chosen:** Chart.js v4.x via CDN (`https://cdn.jsdelivr.net/npm/chart.js`)

**Rationale:**
- **No build step required** — Loads as a UMD/ESM script from CDN, compatible with the project's vanilla JS module architecture
- **Rich plugin ecosystem** — The `chartjs-plugin-annotation` plugin provides exactly the annotation/marker capability needed for loan events
- **Canvas-based** — Performant rendering, built-in responsiveness, and hover tooltip support out of the box
- **Wide adoption** — Well-documented, actively maintained, minimal learning curve
- **Small footprint** — Tree-shakeable in bundled setups, but also works well as a full CDN load (~60KB gzipped)

**CDN Dependencies (added to index.html):**
```html
<script src="https://cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-adapter-date-fns@3/dist/chartjs-adapter-date-fns.bundle.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-annotation@3/dist/chartjs-plugin-annotation.min.js"></script>
```

**Alternatives considered:**
- *Lightweight-charts (TradingView)* — Excellent for financial time-series but opinionated (candlestick-focused), harder to add custom point markers and annotations. Annotation support is more limited.
- *ApexCharts* — Good annotation support but larger bundle (~130KB), and mixed-marker customization (different shapes per point) is less straightforward than Chart.js pointStyle arrays.

## Module Structure

### File: `src/js/ui_components/portfolio_chart.js`

The chart component is a single ES module following the same pattern as `monthly_report.js`:

```javascript
// src/js/ui_components/portfolio_chart.js

/**
 * Portfolio Growth Chart Component.
 * Renders a Chart.js line chart showing portfolio value over time
 * with annotated loan event markers.
 */
import { getMonthlyProjection } from '../api_client/reports.js';
import { formatCurrency } from '../utils/formatters.js';

export function renderPortfolioChart(containerEl, borrowerId, userRole) { ... }

// --- Pure transformation functions (exported for testing) ---
export function transformProjectionData(rows) { ... }
export function classifyEvent(principalChange) { ... }
export function buildChartConfig(chartData) { ... }
export function formatChartCurrency(value) { ... }
export function buildEventAnnotations(events) { ... }
```

### Integration Point in `borrower_portfolio.js`

The chart is invoked inside `renderPortfolioContent()`, after the borrower statistics card and before the "Associated Loans" card:

```javascript
import { renderPortfolioChart } from './portfolio_chart.js';

function renderPortfolioContent(contentEl, data, borrowerId, params) {
    const user = getUser();
    // ... existing stats card HTML ...

    // Chart section placeholder (inserted between stats and loans cards)
    // <div id="portfolio-chart-section"></div>

    // After innerHTML assignment:
    renderPortfolioChart(
        contentEl.querySelector('#portfolio-chart-section'),
        borrowerId,
        user ? user.role : null
    );

    // ... existing loans card, payments, etc. ...
}
```

## Components and Interfaces

### `renderPortfolioChart(containerEl, borrowerId, userRole)`

**Entry point.** Orchestrates the full chart lifecycle.

| Parameter | Type | Description |
|-----------|------|-------------|
| `containerEl` | `HTMLElement` | DOM element to render the chart card into |
| `borrowerId` | `string\|number` | Borrower ID for API call |
| `userRole` | `string\|null` | Authenticated user's role |

**Behavior:**
1. If `userRole` is not `'PORTFOLIO_MANAGER'` or `'ADMIN'`, return immediately (no DOM changes, no API call)
2. Create card container with header "Portfolio Growth Timeline" and loading indicator
3. Call `getMonthlyProjection(borrowerId)`
4. On error → show error message in card body
5. On empty data → show "no data available" message
6. On success → call `transformProjectionData(data)`, then `buildChartConfig(chartData)`, then instantiate `new Chart(canvas, config)`
7. Wrap Chart.js instantiation in try/catch; on failure → console.error + fallback message

### `transformProjectionData(rows)`

**Pure function.** Converts API response rows into a chart-ready data structure.

| Parameter | Type | Description |
|-----------|------|-------------|
| `rows` | `Array<ProjectionRow>` | Raw API response array |

**Returns:** `ChartData` object:
```javascript
{
    // Main line data (sorted chronologically)
    labels: string[],         // period_end dates as ISO strings
    values: number[],         // closing_balance for each period

    // Event markers
    events: Array<{
        date: string,             // period_end ISO string
        openingBalance: number,   // opening_balance (before event)
        closingBalance: number,   // closing_balance (after event)
        principalChange: number,  // raw principal_change value
        eventType: 'DISBURSEMENT' | 'REPAYMENT'
    }>
}
```

**Algorithm:**
1. Sort rows by `period_end` ascending (lexicographic on ISO date strings is equivalent to chronological)
2. Extract `labels` = rows.map(r => r.period_end)
3. Extract `values` = rows.map(r => r.closing_balance)
4. Filter rows where `principal_change !== 0`
5. For each event row, classify via `classifyEvent(principal_change)` and extract opening/closing balances
6. Return structured `ChartData`

### `classifyEvent(principalChange)`

**Pure function.** Returns event type classification.

| Parameter | Type | Description |
|-----------|------|-------------|
| `principalChange` | `number` | The principal_change value from a projection row |

**Returns:** `'DISBURSEMENT'` if > 0, `'REPAYMENT'` if < 0, `null` if === 0.

### `buildChartConfig(chartData)`

**Pure function.** Produces the full Chart.js configuration object.

| Parameter | Type | Description |
|-----------|------|-------------|
| `chartData` | `ChartData` | Output from `transformProjectionData` |

**Returns:** Chart.js configuration object with:
- Type: `'line'`
- Primary dataset: closing_balance line with default small circular points
- Event points: Custom `pointStyle` arrays with `'triangle'` (up) for disbursements and `'triangle'` (rotated/down) for repayments
- Dual data points at event dates: Additional scatter-style points showing opening_balance → closing_balance vertical segments
- Annotation plugin config for event labels
- Scales configuration (time X-axis, Indian currency Y-axis)
- Tooltip callbacks for currency formatting
- Responsive: true

### `formatChartCurrency(value)`

**Pure function.** Formats a number for chart display (Y-axis ticks, tooltip values).

Uses the existing `Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })` pattern consistent with the project's `formatCurrency` utility, but returns a shorter format for axis ticks (e.g., `₹4.25L` for lakhs when values are large, or full format `₹4,25,000` when space permits).

For annotations and tooltips, delegates to the existing `formatCurrency()` from `src/js/utils/formatters.js`.

### `buildEventAnnotations(events)`

**Pure function.** Produces Chart.js annotation plugin configuration for event markers.

| Parameter | Type | Description |
|-----------|------|-------------|
| `events` | `Array<EventData>` | Events from `ChartData.events` |

**Returns:** Annotation plugin config object with:
- A `line` annotation for each event (vertical segment from opening to closing balance)
- A `label` annotation for each event showing date + formatted amount
- Color: green (`#16a34a`) for DISBURSEMENT, red (`#dc2626`) for REPAYMENT

## Data Models

### Input: Monthly Projection API Response (ProjectionRow)

```javascript
// Shape of each element returned by getMonthlyProjection(borrowerId)
{
    period_start: "2024-01-15",      // ISO date string
    period_end: "2024-02-15",        // ISO date string
    opening_balance: 100000.00,      // number
    principal_change: 50000.00,      // number (+ disbursement, - repayment, 0 = none)
    balance_after_event: 150000.00,  // number
    days: 31,                        // number
    interest_accrued: 1250.00,       // number
    closing_balance: 151250.00,      // number
    event_type: "DISBURSEMENT"       // string or empty
}
```

### Internal: ChartData (transform output)

```javascript
{
    labels: ["2024-01-15", "2024-02-15", "2024-03-15", ...],
    values: [100000.00, 151250.00, 152500.00, ...],
    events: [
        {
            date: "2024-02-15",
            openingBalance: 100000.00,
            closingBalance: 151250.00,
            principalChange: 50000.00,
            eventType: "DISBURSEMENT"
        },
        ...
    ]
}
```

### Output: Chart.js Configuration (simplified structure)

```javascript
{
    type: 'line',
    data: {
        labels: [...dates],
        datasets: [
            {
                label: 'Portfolio Value',
                data: [...closingBalances],
                borderColor: '#2563eb',
                pointStyle: [...],    // 'circle' normally, 'triangle' at events
                pointBackgroundColor: [...],  // default blue, green/red at events
                pointRadius: [...],   // small normally, large at events
            }
        ]
    },
    options: {
        responsive: true,
        plugins: {
            title: { display: true, text: 'Portfolio Growth Timeline' },
            annotation: { annotations: {...eventAnnotations} },
            tooltip: { callbacks: { label: formatTooltipLabel } }
        },
        scales: {
            x: { type: 'time', title: { text: 'Date' } },
            y: { title: { text: 'Portfolio Value (₹)' }, ticks: { callback: formatChartCurrency } }
        }
    }
}
```

## Rendering Strategy for Dual Data Points at Events

When a loan event occurs, the chart must show the portfolio value "jump" — displaying both the opening_balance (before) and closing_balance (after) at the same date. Chart.js handles this by:

1. **Primary dataset** — Contains the closing_balance at each period_end. This draws the main line.
2. **Event overlay dataset** — A second dataset (with `showLine: false`) plotted as scatter points at event dates showing the opening_balance values. These appear as hollow circles indicating "before event" values.
3. **Vertical annotation lines** — The annotation plugin draws thin vertical line segments from opening_balance to closing_balance at each event date, visually connecting the "before" and "after" values.

This approach keeps the main line clean while clearly showing event impacts.

## Integration Changes to index.html

The Content-Security-Policy must be updated to allow CDN script loading:

```html
<meta http-equiv="Content-Security-Policy" 
      content="default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline'; connect-src 'self' http://localhost:8000">
```

Three `<script>` tags added before the main module script:

```html
<script src="https://cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-adapter-date-fns@3/dist/chartjs-adapter-date-fns.bundle.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-annotation@3/dist/chartjs-plugin-annotation.min.js"></script>
```

## Error Handling

| Scenario | Behavior |
|----------|----------|
| User role not authorized | `renderPortfolioChart` returns immediately; no DOM changes, no API call |
| API returns error | Card body shows: "Unable to load portfolio chart. Please try again later." |
| API returns empty array / no loans | Card body shows: "No projection data available. Add loans to see portfolio growth." |
| Chart.js not loaded (CDN failure) | try/catch catches `ReferenceError`; logs to console; shows fallback message |
| Chart.js render failure | try/catch around `new Chart()`; logs error; shows "Chart rendering failed" message |
| Any chart error | Does NOT propagate — rest of portfolio page renders normally (chart is isolated in its own card) |

## Responsiveness

- Chart container uses `width: 100%` with Chart.js `responsive: true` and `maintainAspectRatio: true` (16:9 aspect ratio)
- On window resize, Chart.js automatically redraws
- Canvas element fills the card-body container
- Card matches existing responsive grid layout from `layout.css`

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Unauthorized Role Exclusion

*For any* user role string that is not equal to `"PORTFOLIO_MANAGER"` and not equal to `"ADMIN"`, the chart render function shall produce no DOM output and trigger no API calls.

**Validates: Requirements 2.3**

### Property 2: Data Mapping Correctness

*For any* array of valid projection rows, the transformation function shall produce X-axis labels equal to the `period_end` field of each row, and Y-axis values equal to the `closing_balance` field of each row, maintaining a one-to-one correspondence with the input rows (after sorting).

**Validates: Requirements 3.2, 3.3**

### Property 3: Event Identification and Classification

*For any* projection row, the row shall be identified as a loan event if and only if its `principal_change` is non-zero. Furthermore, for any identified event, if `principal_change > 0` then the event type shall be `"DISBURSEMENT"`, and if `principal_change < 0` then the event type shall be `"REPAYMENT"`.

**Validates: Requirements 3.4, 3.5, 3.6**

### Property 4: Chronological Sort Invariant

*For any* permutation of valid projection rows provided as input, the transformation function shall produce output arrays (labels and values) sorted in ascending chronological order by `period_end` date.

**Validates: Requirements 3.7**

### Property 5: Dual Data Points at Event Dates

*For any* set of projection rows containing N loan events (rows with non-zero `principal_change`), the transformed chart data shall include exactly N event entries, each containing both the `opening_balance` and `closing_balance` values from the corresponding source row.

**Validates: Requirements 4.3**

### Property 6: Event Marker Style Determinism

*For any* loan event, the marker visual configuration shall be determined solely by the event type: DISBURSEMENT events produce a green upward-pointing triangle marker, and REPAYMENT events produce a red downward-pointing triangle marker.

**Validates: Requirements 4.4, 4.5**

### Property 7: Annotation Content Completeness

*For any* loan event with a valid date and numeric principal change amount, the generated annotation text shall contain both the formatted date string and the principal change amount formatted in Indian currency format (₹ symbol with Indian thousand separators).

**Validates: Requirements 4.6**

### Property 8: Indian Currency Format Correctness

*For any* non-negative number, the chart currency formatter shall produce a string that starts with the `₹` symbol and uses Indian thousand separators (groups of 3 from the right for the first group, then groups of 2).

**Validates: Requirements 4.7**

## Testing Strategy

### Property-Based Tests (fast-check)

Since the frontend uses vanilla JavaScript with ES modules, property-based tests use **fast-check** (a JavaScript PBT library) with a test runner like Vitest or plain Node.js test runner.

**Configuration:**
- Minimum 100 iterations per property test (`fc.assert(..., { numRuns: 100 })`)
- Each test tagged: `// Feature: portfolio-chart-integration, Property N: <title>`
- Tests located in `test/js/test_portfolio_chart_properties.js`

**Key Generators:**
- `projectionRowArb` — Generates valid projection row objects with realistic date strings, balances, and principal changes
- `roleArb` — Generates arbitrary role strings (for unauthorized role testing, excluding "PORTFOLIO_MANAGER" and "ADMIN")
- `eventRowArb` — Generates projection rows specifically with non-zero principal_change
- `positiveAmountArb` — Generates positive numbers for currency formatting tests

### Unit Tests (Example-Based)

- Chart card DOM structure (card, card-header, card-body, canvas)
- Loading indicator visible during API fetch
- Error message display on API failure
- Empty-state message for no projection data
- Specific known dataset renders correct chart configuration
- Tooltip callback formats values correctly
- Integration: `renderPortfolioChart` called from `renderPortfolioContent`

### Integration Tests

- Full page render with mocked API returning realistic projection data
- Role-based visibility (ADMIN sees chart, VIEWER does not)
- Chart.js CDN load failure graceful degradation
