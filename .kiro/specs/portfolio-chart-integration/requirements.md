# Requirements Document

## Introduction

This feature integrates a client-side JavaScript portfolio growth chart into the Borrower Portfolio page. The chart visualizes portfolio value over time with annotated loan event markers (disbursements and repayments), using data from the existing `/borrowers/{id}/monthly-projection` API endpoint. The chart renders automatically when the page loads, is placed above the "Associated Loans" section, and is accessible only to users with PORTFOLIO_MANAGER or ADMIN roles.

## Glossary

- **Portfolio_Chart**: A client-side JavaScript line chart rendered in the browser that displays portfolio value evolution over time with loan event annotations.
- **Chart_Component**: The JavaScript UI component module responsible for fetching projection data, initializing the charting library, and rendering the Portfolio_Chart within the Borrower Portfolio page.
- **Monthly_Projection_API**: The existing REST endpoint at `/borrowers/{id}/monthly-projection` that returns chronological portfolio records including opening balance, closing balance, principal changes, interest accrued, and event types.
- **Loan_Event_Marker**: A visual annotation on the Portfolio_Chart indicating a disbursement (green upward marker) or repayment (red downward marker) at a specific date.
- **Borrower_Portfolio_Page**: The existing UI page rendered by `borrower_portfolio.js` that displays borrower information, portfolio statistics, associated loans, and payment history.
- **Indian_Currency_Format**: Monetary formatting using the ₹ symbol with Indian thousand separators (e.g., ₹4,25,000).
- **Projection_Row**: A single data record returned by the Monthly_Projection_API containing fields: period_start, period_end, opening_balance, principal_change, balance_after_event, days, interest_accrued, closing_balance, and event_type.

## Requirements

### Requirement 1: Chart Placement and Page Integration

**User Story:** As a portfolio manager, I want to see a portfolio growth chart on the Borrower Portfolio page above the associated loans section, so that I can visually assess borrower portfolio performance at a glance.

#### Acceptance Criteria

1. THE Chart_Component SHALL render the Portfolio_Chart within the Borrower_Portfolio_Page, positioned between the borrower statistics card and the "Associated Loans" section.
2. WHEN the Borrower_Portfolio_Page loads, THE Chart_Component SHALL automatically fetch data from the Monthly_Projection_API and render the Portfolio_Chart without requiring user interaction.
3. THE Chart_Component SHALL render the Portfolio_Chart inside a card container that matches the existing visual style of the Borrower_Portfolio_Page (card with header and body sections).
4. WHILE the Monthly_Projection_API request is in progress, THE Chart_Component SHALL display a loading indicator within the chart card container.

### Requirement 2: Access Control

**User Story:** As a system administrator, I want the chart to be visible only to authorized roles, so that sensitive financial data is restricted to appropriate users.

#### Acceptance Criteria

1. WHEN the authenticated user has the role PORTFOLIO_MANAGER, THE Chart_Component SHALL render the Portfolio_Chart section on the Borrower_Portfolio_Page.
2. WHEN the authenticated user has the role ADMIN, THE Chart_Component SHALL render the Portfolio_Chart section on the Borrower_Portfolio_Page.
3. WHEN the authenticated user has a role other than PORTFOLIO_MANAGER or ADMIN, THE Chart_Component SHALL not render the Portfolio_Chart section or fetch projection data.

### Requirement 3: Data Fetching and Transformation

**User Story:** As a portfolio manager, I want the chart to use the same projection data as the Monthly Report table, so that the visualization is consistent with the tabular data I already trust.

#### Acceptance Criteria

1. THE Chart_Component SHALL fetch portfolio data by calling the existing `getMonthlyProjection(borrowerId)` API client function from `src/js/api_client/reports.js`.
2. THE Chart_Component SHALL use the `period_end` field from each Projection_Row as the X-axis date value.
3. THE Chart_Component SHALL use the `closing_balance` field from each Projection_Row as the primary Y-axis value representing portfolio value.
4. THE Chart_Component SHALL identify Loan_Event_Markers by detecting Projection_Rows where the `principal_change` field is non-zero.
5. WHEN a Projection_Row has a positive `principal_change` value, THE Chart_Component SHALL classify that row as a DISBURSEMENT event.
6. WHEN a Projection_Row has a negative `principal_change` value, THE Chart_Component SHALL classify that row as a REPAYMENT event.
7. THE Chart_Component SHALL sort all Projection_Rows by `period_end` in ascending chronological order before rendering.

### Requirement 4: Chart Visual Design

**User Story:** As a portfolio manager, I want the chart to clearly show portfolio growth with distinct markers for loan events, so that I can quickly identify disbursements and repayments over time.

#### Acceptance Criteria

1. THE Portfolio_Chart SHALL render as a line chart with the X-axis representing dates (period_end) and the Y-axis representing portfolio value (closing_balance).
2. THE Portfolio_Chart SHALL display a continuous line connecting all data points in chronological order to show portfolio value progression.
3. FOR every Loan_Event date, THE Portfolio_Chart SHALL render two distinct balance points on the same date: the `opening_balance` (before the event) and the `closing_balance` (after the event), connected by a vertical line segment showing the event impact.
4. WHEN the Loan_Event is a DISBURSEMENT, THE Portfolio_Chart SHALL display a green upward-pointing marker at the closing balance point with a size larger than regular data points.
5. WHEN the Loan_Event is a REPAYMENT, THE Portfolio_Chart SHALL display a red downward-pointing marker at the closing balance point with a size larger than regular data points.
6. THE Portfolio_Chart SHALL display annotations for each Loan_Event_Marker showing the event date and the principal change amount in Indian_Currency_Format.
7. THE Portfolio_Chart SHALL format the Y-axis values in Indian_Currency_Format using the ₹ symbol with Indian thousand separators.
8. THE Portfolio_Chart SHALL display a chart title "Portfolio Growth Timeline" and axis labels "Date" (X-axis) and "Portfolio Value (₹)" (Y-axis).
9. THE Portfolio_Chart SHALL display a background grid for readability.
10. THE Portfolio_Chart SHALL display date labels on the X-axis formatted for readability with appropriate tick intervals based on the data range.
11. THE Portfolio_Chart SHALL be responsive and resize to fit the available container width.

### Requirement 5: Charting Library Integration

**User Story:** As a developer, I want the chart implemented using a well-suited client-side charting library, so that the chart is performant, interactive, and maintainable.

#### Acceptance Criteria

1. THE Chart_Component SHALL use a client-side JavaScript charting library capable of rendering line charts with custom point markers and annotations.
2. THE Chart_Component SHALL load the charting library without introducing a build step, compatible with the project's vanilla JavaScript module-based architecture.
3. THE Chart_Component SHALL render the chart into a canvas or SVG element within the chart card container.
4. THE Portfolio_Chart SHALL support hover tooltips that display the date and portfolio value for any data point when the user hovers over the chart.

### Requirement 6: Error Handling

**User Story:** As a portfolio manager, I want clear feedback when chart data cannot be loaded, so that I understand why the visualization is unavailable.

#### Acceptance Criteria

1. IF the Monthly_Projection_API returns an error response, THEN THE Chart_Component SHALL display an error message within the chart card indicating that the chart could not be loaded.
2. IF the Monthly_Projection_API returns an empty data array or no active loans exist for the borrower, THEN THE Chart_Component SHALL display an informational message indicating that no projection data is available for charting.
3. IF the charting library fails to initialize or render, THEN THE Chart_Component SHALL log the error to the browser console and display a fallback message to the user within the chart container.
4. THE Chart_Component SHALL not prevent the rest of the Borrower_Portfolio_Page from rendering when an error occurs during chart initialization or data fetching.

### Requirement 7: Module Structure

**User Story:** As a developer, I want the chart component organized as a separate module following the existing project conventions, so that the codebase remains maintainable and consistent.

#### Acceptance Criteria

1. THE Chart_Component SHALL be implemented as a separate JavaScript module within the `src/js/ui_components/` directory, following the existing component-based pattern used by other UI modules.
2. THE Chart_Component SHALL export a render function that accepts a container element and the borrower ID as parameters, consistent with the pattern used by `renderMonthlyReportSection`.
3. THE Chart_Component SHALL not modify existing API endpoint logic, database schema, or backend code.
4. THE Borrower_Portfolio_Page module SHALL import and invoke the Chart_Component render function within the `renderPortfolioContent` function, after the borrower statistics card and before the associated loans card.
