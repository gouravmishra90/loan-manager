# Implementation Plan: Portfolio Visualization

## Overview

Implement a standalone Python script (`backend/utils/portfolio_visualizer.py`) that reads Monthly Projection Report Excel files, computes summary financial metrics, and generates an interactive matplotlib chart with loan event annotations. The implementation follows a pipeline architecture with pure-function core, modular design, and property-based testing using Hypothesis.

## Tasks

- [x] 1. Set up module structure and data classes
  - [x] 1.1 Create `backend/utils/portfolio_visualizer.py` with module docstring, imports, logging setup, and optional dependency imports (adjustText, mplcursors) using try/except pattern
    - Import pandas, matplotlib, openpyxl, sys, logging, dataclasses
    - Configure logging with appropriate format
    - Use try/except for adjustText and mplcursors imports, setting availability flags
    - Ensure module is importable without executing visualization logic
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.8_

  - [x] 1.2 Define data classes `LoanEvent`, `SummaryMetrics`, and `ChartData`
    - Implement `LoanEvent` with fields: date (datetime), amount (float), event_type (str), closing_balance (float)
    - Implement `SummaryMetrics` with fields: total_principal_disbursed, total_loan_events, current_portfolio_value, total_interest_earned, portfolio_growth_percentage
    - Implement `ChartData` with fields: dates, values, event_dates, event_opening_balances, event_closing_balances, event_types
    - _Requirements: 2.3, 3.1, 3.2, 3.3, 3.4, 3.5_

- [x] 2. Implement input layer (file reading, column resolution, parsing)
  - [x] 2.1 Implement `read_report(file_path: str) -> pd.DataFrame`
    - Read first sheet of Excel file using pandas with openpyxl engine
    - Log error with file path and call sys.exit(1) on file not found or invalid Excel
    - _Requirements: 1.1, 1.4_

  - [x] 2.2 Implement `resolve_columns(df: pd.DataFrame, required_columns: list[str]) -> dict[str, str]`
    - Match column headers using case-insensitive, whitespace-normalized comparison
    - Return mapping of logical name to actual column name
    - Log error naming all missing columns and exit with non-zero status if any are missing
    - _Requirements: 1.2, 1.3_

  - [x] 2.3 Write property tests for column resolution (Properties 1, 2)
    - **Property 1: Column Resolution Position Invariance** — For any permutation of required column positions, the resolver SHALL identify all required columns correctly
    - **Property 2: Missing Column Error Completeness** — For any DataFrame missing required columns, the resolver SHALL report an error naming every missing column
    - Test file: `test/test_prop_portfolio_viz_columns.py`
    - **Validates: Requirements 1.2, 1.3**

  - [x] 2.4 Implement `parse_dates(series: pd.Series) -> tuple[pd.Series, list[int]]`
    - Support YYYY-MM-DD, DD-MM-YYYY, DD/MM/YYYY formats with day-first interpretation
    - Return parsed series and list of excluded row indices for unparseable values
    - _Requirements: 7.1, 1.5_

  - [x] 2.5 Implement `parse_numeric(series: pd.Series) -> tuple[pd.Series, list[int]]`
    - Strip ₹, commas, whitespace, and other currency symbols before parsing as float64
    - Return parsed series and list of excluded row indices
    - _Requirements: 7.2, 7.3, 7.5_

  - [x] 2.6 Write property tests for parsing (Properties 10, 11, 3)
    - **Property 10: Date Parsing Round-Trip** — For any valid date in supported formats, parsing SHALL produce the correct datetime
    - **Property 11: Numeric Formatting Strip Round-Trip** — For any float formatted with Indian currency characters, stripping and parsing SHALL recover the original value
    - **Property 3: Invalid Data Row Exclusion** — Validation SHALL exclude exactly invalid rows and preserve all valid rows
    - Test file: `test/test_prop_portfolio_viz_parsing.py`
    - **Validates: Requirements 7.1, 7.3, 1.5, 7.5**

  - [x] 2.7 Implement `validate_and_clean(df: pd.DataFrame, column_map: dict[str, str]) -> pd.DataFrame`
    - Orchestrate date and numeric parsing using parse_dates and parse_numeric
    - Log warnings for excluded rows with row indices
    - Sort by End Date ascending
    - Exit with error if no valid rows remain
    - _Requirements: 1.5, 1.6, 7.4_

  - [x] 2.8 Write property test for chronological sort (Property 12)
    - **Property 12: Chronological Sort Invariant** — Output of validate_and_clean SHALL be sorted in ascending order by End Date
    - Test file: `test/test_prop_portfolio_viz_sort.py`
    - **Validates: Requirements 7.4**

- [x] 3. Checkpoint - Verify input layer
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. Implement processing layer (event identification, metrics computation)
  - [x] 4.1 Implement `identify_events(df: pd.DataFrame) -> list[LoanEvent]`
    - Identify rows where Principal Change ≠ 0
    - Classify by case-insensitive Event Type matching against "DISBURSEMENT" and "REPAYMENT"
    - Log warning and exclude events with unrecognized event types
    - Extract End Date, Principal Change, Event Type, and Closing Balance into LoanEvent instances
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [x] 4.2 Write property tests for event identification (Properties 4, 5)
    - **Property 4: Loan Event Classification Correctness** — A record SHALL be classified as a LoanEvent iff Principal Change is non-zero, with type determined by case-insensitive matching
    - **Property 5: Unrecognized Event Type Exclusion** — Events with unrecognized types SHALL be excluded from annotations
    - Test file: `test/test_prop_portfolio_viz_events.py`
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.4**

  - [x] 4.3 Implement `compute_metrics(df: pd.DataFrame) -> SummaryMetrics`
    - Compute Total Principal Disbursed as sum of Principal Change, rounded to 2dp
    - Compute Total Loan Events as count of records where Principal Change ≠ 0
    - Compute Current Portfolio Value as Closing Balance of last chronological record, rounded to 2dp
    - Compute Total Interest Earned as Current Portfolio Value - Total Principal Disbursed, rounded to 2dp
    - Compute Portfolio Growth Percentage with division-by-zero guard (return 0 if disbursed = 0)
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.7_

  - [x] 4.4 Implement `format_indian_currency(amount: float) -> str`
    - Format with ₹ prefix and Indian thousand separators (e.g., 425000.50 → "₹4,25,000.50")
    - Handle both integer and decimal amounts correctly
    - _Requirements: 3.6, 4.17_

  - [x] 4.5 Write property tests for metrics and formatting (Properties 6, 8, 9)
    - **Property 6: Summary Metrics Algebraic Consistency** — Computed metrics SHALL satisfy the defined algebraic relationships
    - **Property 8: Annotation Format Correctness** — Formatted annotation SHALL contain DD-MMM-YYYY date and Indian currency amount
    - **Property 9: Summary Metrics CSV Round-Trip** — Writing to CSV and reading back SHALL produce equivalent values
    - Test file: `test/test_prop_portfolio_viz_metrics.py`
    - **Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.7, 4.13, 5.3**

- [x] 5. Checkpoint - Verify processing layer
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Implement output layer (chart generation, file export)
  - [x] 6.1 Implement `build_chart_data(df: pd.DataFrame, events: list[LoanEvent]) -> ChartData`
    - Prepare dates and closing balance values for the main line
    - Insert dual data points (Opening Balance, Closing Balance) for each event date
    - Populate event_dates, event_opening_balances, event_closing_balances, event_types lists
    - _Requirements: 4.1, 4.2, 4.4, 4.9_

  - [x] 6.2 Write property test for chart dual points (Property 7)
    - **Property 7: Chart Dual Points for Loan Events** — Chart data SHALL contain exactly two balance data points for each event date
    - Test file: `test/test_prop_portfolio_viz_events.py`
    - **Validates: Requirements 4.4**

  - [x] 6.3 Implement `format_annotation(event: LoanEvent) -> str`
    - Format annotation with DD-MMM-YYYY date and Indian currency amount
    - _Requirements: 4.13_

  - [x] 6.4 Implement `generate_chart(chart_data: ChartData, events: list[LoanEvent]) -> matplotlib.figure.Figure`
    - Create figure with 14×8 inch size
    - Plot continuous solid line with 2-point thickness
    - Add 4-point markers at all data points
    - Add green triangle-up (10pt) markers for disbursements
    - Add red triangle-down (10pt) markers for repayments
    - Draw vertical line segments connecting Opening Balance to Closing Balance at event dates
    - Add annotations with smart placement (adjustText) or fallback offset placement
    - Format X-axis with 45° rotated date labels
    - Format Y-axis with Indian currency format
    - Add grid, title "Borrower Portfolio Growth Timeline", and axis labels
    - Enable mplcursors hover tooltips if available
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 4.10, 4.11, 4.12, 4.13, 4.14, 4.15, 4.16, 4.17, 4.18, 4.20_

  - [x] 6.5 Implement `save_outputs(fig: matplotlib.figure.Figure, metrics: SummaryMetrics) -> None`
    - Save PNG as `borrower_portfolio_growth.png` with 150 DPI minimum
    - Save CSV as `borrower_portfolio_summary.csv` with header row and data row
    - Log error and continue if PNG write fails
    - Log error and continue if CSV write fails
    - _Requirements: 5.1, 5.3, 5.4, 5.5_

- [x] 7. Implement main entry point and wire pipeline together
  - [x] 7.1 Implement `main(file_path: str) -> None`
    - Orchestrate full pipeline: read_report → resolve_columns → validate_and_clean → identify_events → compute_metrics → format and print metrics to console → build_chart_data → generate_chart → save_outputs → plt.show()
    - Handle insufficient data scenario (log error, exit)
    - _Requirements: 3.6, 3.8, 4.19, 5.1, 5.2, 6.1_

  - [x] 7.2 Add `if __name__ == "__main__"` block with argparse or sys.argv handling
    - Accept file path as command-line argument
    - Call main() with provided path
    - _Requirements: 6.6, 6.8_

- [x] 8. Final checkpoint - Full integration verification
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties from the design document
- Unit tests validate specific examples and edge cases
- The script uses Python's logging module exclusively — no print statements for errors/warnings
- Optional dependencies (adjustText, mplcursors) use graceful degradation pattern
- All monetary values use Indian currency formatting (₹ with Indian separators)

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["2.1", "2.2"] },
    { "id": 3, "tasks": ["2.3", "2.4", "2.5"] },
    { "id": 4, "tasks": ["2.6", "2.7"] },
    { "id": 5, "tasks": ["2.8", "4.1", "4.3", "4.4"] },
    { "id": 6, "tasks": ["4.2", "4.5"] },
    { "id": 7, "tasks": ["6.1", "6.3"] },
    { "id": 8, "tasks": ["6.2", "6.4", "6.5"] },
    { "id": 9, "tasks": ["7.1"] },
    { "id": 10, "tasks": ["7.2"] }
  ]
}
```
