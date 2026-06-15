# Implementation Plan: Portfolio Chart Integration

## Overview

Implement a Chart.js-based portfolio growth chart as a new JavaScript module (`portfolio_chart.js`) integrated into the Borrower Portfolio page. The chart visualizes portfolio value over time with annotated loan event markers (disbursements/repayments), using data from the existing monthly projection API. Implementation follows the project's vanilla JavaScript module pattern with CDN-loaded Chart.js dependencies.

## Tasks

- [x] 1. CDN setup and index.html configuration
  - [x] 1.1 Add Chart.js CDN scripts and update Content-Security-Policy
    - Add three `<script>` tags to `src/index.html` before the main module script: Chart.js v4 UMD, chartjs-adapter-date-fns v3 bundle, and chartjs-plugin-annotation v3
    - Update the `Content-Security-Policy` meta tag to allow `script-src 'self' https://cdn.jsdelivr.net`
    - _Requirements: 5.1, 5.2_

- [x] 2. Create portfolio chart module with pure transformation functions
  - [x] 2.1 Create `src/js/ui_components/portfolio_chart.js` with module skeleton and exports
    - Create the new module file with imports from `../api_client/reports.js` and `../utils/formatters.js`
    - Export the public API: `renderPortfolioChart`, `transformProjectionData`, `classifyEvent`, `buildChartConfig`, `formatChartCurrency`, `buildEventAnnotations`
    - _Requirements: 7.1, 7.2_

  - [x] 2.2 Implement `classifyEvent(principalChange)` function
    - Return `'DISBURSEMENT'` if principalChange > 0, `'REPAYMENT'` if < 0, `null` if === 0
    - _Requirements: 3.4, 3.5, 3.6_

  - [x] 2.3 Implement `transformProjectionData(rows)` function
    - Sort rows by `period_end` ascending
    - Extract `labels` array (period_end values) and `values` array (closing_balance values)
    - Filter rows with non-zero `principal_change` and build events array with `date`, `openingBalance`, `closingBalance`, `principalChange`, and `eventType` fields
    - _Requirements: 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

  - [x] 2.4 Implement `formatChartCurrency(value)` function
    - Format numbers using `Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })` pattern
    - Produce strings starting with ₹ and using Indian thousand separators (groups of 3, then 2)
    - _Requirements: 4.7_

  - [x] 2.5 Implement `buildEventAnnotations(events)` function
    - Generate Chart.js annotation plugin config with vertical line annotations from openingBalance to closingBalance at each event date
    - Generate label annotations showing formatted date and principal change in Indian currency format
    - Use green (`#16a34a`) for DISBURSEMENT, red (`#dc2626`) for REPAYMENT
    - _Requirements: 4.3, 4.5, 4.6_

  - [x] 2.6 Implement `buildChartConfig(chartData)` function
    - Produce full Chart.js config object of type `'line'` with primary dataset using `chartData.labels` and `chartData.values`
    - Configure `pointStyle` arrays: `'triangle'` for event points (rotated for repayments), `'circle'` for normal points
    - Configure `pointBackgroundColor` arrays: green for disbursements, red for repayments, default blue
    - Configure `pointRadius` arrays: larger size at event points
    - Add second overlay dataset for opening_balance scatter points at event dates
    - Set scales: time-based X-axis with title "Date", linear Y-axis with title "Portfolio Value (₹)" and `formatChartCurrency` tick callback
    - Set plugins: title "Portfolio Growth Timeline", annotation config from `buildEventAnnotations`, tooltip callbacks using `formatCurrency`
    - Set `responsive: true`, `maintainAspectRatio: true`
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 4.10, 4.11, 5.3, 5.4_

- [x] 3. Checkpoint - Verify transformation functions
  - Ensure all pure transformation functions are implemented and exported correctly. Ensure all tests pass, ask the user if questions arise.

- [x] 4. Implement chart rendering and error handling
  - [x] 4.1 Implement `renderPortfolioChart(containerEl, borrowerId, userRole)` entry point
    - Check if `userRole` is `'PORTFOLIO_MANAGER'` or `'ADMIN'`; if not, return immediately with no DOM changes or API calls
    - Create card container HTML matching existing page style (card with header "Portfolio Growth Timeline" and body section)
    - Show loading indicator inside card body during API fetch
    - Call `getMonthlyProjection(borrowerId)` and handle the response pipeline: transform → build config → render chart
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3_

  - [x] 4.2 Implement error and empty-state handling
    - On API error: display "Unable to load portfolio chart. Please try again later." in card body
    - On empty data array: display "No projection data available. Add loans to see portfolio growth."
    - Wrap `new Chart(canvas, config)` in try/catch; on failure log to console and show "Chart rendering failed" fallback message
    - Ensure errors do not propagate — rest of page renders normally
    - _Requirements: 6.1, 6.2, 6.3, 6.4_

- [x] 5. Integrate chart into Borrower Portfolio page
  - [x] 5.1 Modify `src/js/ui_components/borrower_portfolio.js` to import and invoke the chart
    - Add import for `renderPortfolioChart` from `./portfolio_chart.js`
    - Insert a `<div id="portfolio-chart-section"></div>` placeholder in the `renderPortfolioContent` function HTML between the borrower stats card and "Associated Loans" card
    - Call `renderPortfolioChart(contentEl.querySelector('#portfolio-chart-section'), borrowerId, user.role)` after innerHTML assignment
    - _Requirements: 1.1, 7.3, 7.4_

- [x] 6. Checkpoint - Verify end-to-end integration
  - Ensure the chart renders correctly when viewing a borrower portfolio page with active loans. Ensure all tests pass, ask the user if questions arise.

- [x] 7. Property-based tests for transformation functions
  - [x] 7.1 Set up test file and fast-check generators
    - Create `test/js/test_portfolio_chart_properties.js` with fast-check imports
    - Implement `projectionRowArb` generator for valid projection row objects with realistic dates, balances, and principal changes
    - Implement `roleArb` generator for arbitrary role strings excluding "PORTFOLIO_MANAGER" and "ADMIN"
    - Implement `eventRowArb` generator for rows with non-zero principal_change
    - Implement `positiveAmountArb` generator for currency formatting tests
    - _Requirements: 3.2, 3.3, 3.4_

  - [x] 7.2 Write property test for Property 1: Unauthorized Role Exclusion
    - **Property 1: Unauthorized Role Exclusion**
    - For any role not equal to "PORTFOLIO_MANAGER" or "ADMIN", `renderPortfolioChart` produces no DOM output and triggers no API calls
    - **Validates: Requirement 2.3**

  - [x] 7.3 Write property test for Property 2: Data Mapping Correctness
    - **Property 2: Data Mapping Correctness**
    - For any array of valid projection rows, `transformProjectionData` produces labels equal to `period_end` fields and values equal to `closing_balance` fields, in one-to-one correspondence after sorting
    - **Validates: Requirements 3.2, 3.3**

  - [x] 7.4 Write property test for Property 3: Event Identification and Classification
    - **Property 3: Event Identification and Classification**
    - For any projection row, the row is identified as an event iff `principal_change !== 0`; positive → DISBURSEMENT, negative → REPAYMENT
    - **Validates: Requirements 3.4, 3.5, 3.6**

  - [x] 7.5 Write property test for Property 4: Chronological Sort Invariant
    - **Property 4: Chronological Sort Invariant**
    - For any permutation of valid projection rows, `transformProjectionData` produces output sorted ascending by `period_end`
    - **Validates: Requirement 3.7**

  - [x] 7.6 Write property test for Property 5: Dual Data Points at Event Dates
    - **Property 5: Dual Data Points at Event Dates**
    - For any set of rows with N events, the transformed data includes exactly N event entries each containing both `openingBalance` and `closingBalance` from the source row
    - **Validates: Requirement 4.3**

  - [x] 7.7 Write property test for Property 6: Event Marker Style Determinism
    - **Property 6: Event Marker Style Determinism**
    - For any loan event, marker style is determined solely by event type: DISBURSEMENT → green upward triangle, REPAYMENT → red downward triangle
    - **Validates: Requirements 4.4, 4.5**

  - [x] 7.8 Write property test for Property 7: Annotation Content Completeness
    - **Property 7: Annotation Content Completeness**
    - For any event with valid date and numeric principal change, the annotation contains both the formatted date and amount in Indian currency format
    - **Validates: Requirement 4.6**

  - [x] 7.9 Write property test for Property 8: Indian Currency Format Correctness
    - **Property 8: Indian Currency Format Correctness**
    - For any non-negative number, `formatChartCurrency` produces a string starting with ₹ and using Indian thousand separators
    - **Validates: Requirement 4.7**

- [x] 8. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties from the design document using fast-check
- Pure transformation functions are separated from rendering for testability
- Chart.js and plugins are loaded via CDN — no build step required
- The existing `formatCurrency` utility from `src/js/utils/formatters.js` is reused where possible

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "2.1"] },
    { "id": 1, "tasks": ["2.2", "2.3", "2.4"] },
    { "id": 2, "tasks": ["2.5", "2.6"] },
    { "id": 3, "tasks": ["4.1", "4.2"] },
    { "id": 4, "tasks": ["5.1"] },
    { "id": 5, "tasks": ["7.1"] },
    { "id": 6, "tasks": ["7.2", "7.3", "7.4", "7.5", "7.6", "7.7", "7.8", "7.9"] }
  ]
}
```
