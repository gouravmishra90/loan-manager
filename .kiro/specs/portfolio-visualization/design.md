# Design Document: Portfolio Visualization

## Overview

This feature implements a standalone Python script (`portfolio_visualizer.py`) that reads a Monthly Projection Report Excel workbook, computes summary financial metrics, and produces an interactive matplotlib chart showing portfolio value evolution over time with annotated loan events.

The script is designed as a self-contained module that can be imported or run standalone. It integrates into the existing Loan Management System without modifying any backend, frontend, or database components. The architecture prioritizes modularity, robust input parsing, and graceful degradation when optional dependencies are unavailable.

**Key Design Decisions:**
- Pure-function core with side effects at the edges (file I/O, display) for testability
- Column resolution by name (not index) for resilience to spreadsheet layout changes
- Optional dependency pattern (adjustText, mplcursors) using try/except imports
- Indian currency formatting as a reusable utility function
- Logging-based error reporting (no unhandled exceptions)

## Architecture

```mermaid
flowchart TD
    A[Excel File Path] --> B[Input Reader]
    B --> C[Column Resolver]
    C --> D[Data Parser & Validator]
    D --> E[Event Identifier]
    D --> F[Metrics Computer]
    E --> G[Chart Generator]
    F --> G
    F --> H[Output Handler]
    G --> H
    H --> I[PNG File]
    H --> J[CSV File]
    H --> K[Interactive Display]
```

The script follows a pipeline architecture with clear separation between:
1. **Input Layer** — File reading, column resolution, data parsing
2. **Processing Layer** — Event identification, metrics computation
3. **Output Layer** — Chart generation, file export, display

Data flows unidirectionally from input through processing to output. Each stage operates on validated pandas DataFrames or typed Python data structures.

## Components and Interfaces

### Module: `portfolio_visualizer.py`

Located at `backend/utils/portfolio_visualizer.py` to align with existing utility module conventions.

### Functions

#### `read_report(file_path: str) -> pd.DataFrame`
Reads the Excel file and returns a raw DataFrame from the first sheet.
- Uses `pandas.read_excel()` with `engine='openpyxl'`
- Raises no exceptions; logs errors and calls `sys.exit(1)` on failure

#### `resolve_columns(df: pd.DataFrame, required_columns: list[str]) -> dict[str, str]`
Maps logical column names to actual DataFrame column names using case-insensitive, whitespace-normalized matching.
- Returns a mapping `{logical_name: actual_column_name}`
- Logs error and exits if any required column is missing

#### `parse_dates(series: pd.Series) -> tuple[pd.Series, list[int]]`
Parses a pandas Series into datetime objects with day-first interpretation.
- Returns `(parsed_series, excluded_row_indices)`
- Supports YYYY-MM-DD, DD-MM-YYYY, DD/MM/YYYY formats

#### `parse_numeric(series: pd.Series) -> tuple[pd.Series, list[int]]`
Strips formatting characters (₹, commas, spaces, currency symbols) and parses as float64.
- Returns `(parsed_series, excluded_row_indices)`

#### `validate_and_clean(df: pd.DataFrame, column_map: dict[str, str]) -> pd.DataFrame`
Orchestrates date and numeric parsing, excludes invalid rows, sorts by End Date.
- Logs warnings for excluded rows
- Exits if no valid rows remain

#### `identify_events(df: pd.DataFrame) -> list[LoanEvent]`
Identifies loan events where Principal Change ≠ 0.
- Classifies by case-insensitive Event Type matching
- Excludes unrecognized event types with warning

#### `compute_metrics(df: pd.DataFrame) -> SummaryMetrics`
Computes the five summary metrics from the validated DataFrame.
- Handles division-by-zero for growth percentage
- All monetary values rounded to 2 decimal places

#### `format_indian_currency(amount: float) -> str`
Formats a numeric amount using Indian thousand separators with ₹ prefix.
- Example: `425000.50` → `"₹4,25,000.50"`

#### `build_chart_data(df: pd.DataFrame, events: list[LoanEvent]) -> ChartData`
Prepares the data structures needed for chart rendering, including dual data points for event dates.

#### `generate_chart(chart_data: ChartData, events: list[LoanEvent]) -> matplotlib.figure.Figure`
Creates the matplotlib figure with all visual elements (line, markers, annotations, formatting).

#### `format_annotation(event: LoanEvent) -> str`
Formats an event annotation string with DD-MMM-YYYY date and Indian currency amount.

#### `save_outputs(fig: matplotlib.figure.Figure, metrics: SummaryMetrics) -> None`
Saves PNG chart and CSV summary, with graceful degradation on write failure.

#### `main(file_path: str) -> None`
Entry point orchestrating the full pipeline.

### Data Classes

```python
@dataclass
class LoanEvent:
    date: datetime
    amount: float          # Principal Change value
    event_type: str        # "DISBURSEMENT" or "REPAYMENT"
    closing_balance: float # Balance after event

@dataclass
class SummaryMetrics:
    total_principal_disbursed: float
    total_loan_events: int
    current_portfolio_value: float
    total_interest_earned: float
    portfolio_growth_percentage: float

@dataclass
class ChartData:
    dates: list[datetime]
    values: list[float]
    event_dates: list[datetime]
    event_opening_balances: list[float]
    event_closing_balances: list[float]
    event_types: list[str]
```

## Data Models

### Input: Monthly Projection Report Schema

| Column Name | Type | Required | Notes |
|---|---|---|---|
| Start Date | date | Yes | Parsed with day-first interpretation |
| End Date | date | Yes | Primary timeline axis |
| Opening Balance | numeric | Yes | Balance before any event on this date |
| Principal Change | numeric | Yes | Non-zero indicates loan event |
| Balance After Event | numeric | Yes | Balance after principal change |
| Days | numeric | Yes | Day count for period |
| Interest Accrued | numeric | Yes | Interest for the period |
| Closing Balance | numeric | Yes | Final balance (Y-axis value) |
| Event Type | string | Yes | "DISBURSEMENT", "REPAYMENT", or empty |

### Output: Summary CSV Schema

| Column | Type | Example |
|---|---|---|
| Total Principal Disbursed | float | 425000.00 |
| Total Loan Events | int | 5 |
| Current Portfolio Value | float | 487250.75 |
| Total Interest Earned | float | 62250.75 |
| Portfolio Growth Percentage | float | 14.65 |

### Output: PNG Chart

- Filename: `borrower_portfolio_growth.png`
- Resolution: 150 DPI minimum
- Figure size: 14×8 inches

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Column Resolution Position Invariance

*For any* permutation of required column positions in a valid Excel spreadsheet, the Column_Resolver SHALL identify all required columns correctly, producing the same logical-to-actual mapping regardless of column order.

**Validates: Requirements 1.2**

### Property 2: Missing Column Error Completeness

*For any* DataFrame missing at least one required column, the Column_Resolver SHALL report an error that names every missing column.

**Validates: Requirements 1.3**

### Property 3: Invalid Data Row Exclusion

*For any* DataFrame containing rows with unparseable date or numeric values, the validation step SHALL exclude exactly those rows (and only those rows) from the output, while preserving all rows with valid data.

**Validates: Requirements 1.5, 7.5**

### Property 4: Loan Event Classification Correctness

*For any* record in a validated DataFrame, the record SHALL be classified as a Loan_Event if and only if its Principal Change value is non-zero; and its event type classification SHALL be determined by case-insensitive matching of the Event Type field against "DISBURSEMENT" and "REPAYMENT", with matching preserving the extracted End Date, Principal Change, and Event Type fields from the source record.

**Validates: Requirements 2.1, 2.2, 2.3**

### Property 5: Unrecognized Event Type Exclusion

*For any* Loan_Event record whose Event Type value does not case-insensitively match "DISBURSEMENT" or "REPAYMENT", that record SHALL be excluded from the event annotations list.

**Validates: Requirements 2.4**

### Property 6: Summary Metrics Algebraic Consistency

*For any* valid DataFrame with at least one record, the computed summary metrics SHALL satisfy:
- Total Principal Disbursed = sum(Principal Change) rounded to 2dp
- Total Loan Events = count of records where Principal Change ≠ 0
- Current Portfolio Value = Closing Balance of the last chronological record, rounded to 2dp
- Total Interest Earned = Current Portfolio Value - Total Principal Disbursed, rounded to 2dp
- Portfolio Growth Percentage = ((Current Portfolio Value - Total Principal Disbursed) / Total Principal Disbursed) × 100, rounded to 2dp (or 0 if Total Principal Disbursed = 0)

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.7**

### Property 7: Chart Dual Points for Loan Events

*For any* set of loan events in a validated dataset, the chart data SHALL contain exactly two balance data points for each event date: the Opening Balance (before event) and the Closing Balance (after event).

**Validates: Requirements 4.4**

### Property 8: Annotation Format Correctness

*For any* LoanEvent with a valid date and numeric amount, the formatted annotation string SHALL contain the date in DD-MMM-YYYY format and the amount in Indian_Currency_Format (₹ with Indian thousand separators).

**Validates: Requirements 4.13**

### Property 9: Summary Metrics CSV Round-Trip

*For any* valid SummaryMetrics, writing to CSV and reading back SHALL produce values equal to the original metrics (within floating-point tolerance for monetary values).

**Validates: Requirements 5.3**

### Property 10: Date Parsing Round-Trip

*For any* valid date formatted as YYYY-MM-DD, DD-MM-YYYY, or DD/MM/YYYY, parsing it with the date parser SHALL produce a datetime object representing the same calendar date.

**Validates: Requirements 7.1**

### Property 11: Numeric Formatting Strip Round-Trip

*For any* valid floating-point number formatted with Indian currency characters (₹, commas, spaces), stripping formatting characters and parsing SHALL produce the original numeric value.

**Validates: Requirements 7.3**

### Property 12: Chronological Sort Invariant

*For any* DataFrame with valid End Date values, the output of validate_and_clean SHALL be sorted in ascending chronological order by End Date.

**Validates: Requirements 7.4**

## Error Handling

| Scenario | Behavior | Exit Code |
|---|---|---|
| File not found / invalid Excel | Log error with file path, exit | 1 |
| Missing required column(s) | Log error naming missing columns, exit | 1 |
| All rows have invalid dates | Log error "no valid data remains", exit | 1 |
| Some rows have invalid dates | Log warning with row indices, exclude rows | — |
| Some rows have invalid numerics | Log warning with row/column, exclude rows | — |
| No valid records after filtering | Log error "insufficient data", exit | 1 |
| Unrecognized Event Type | Log warning with value, exclude from annotations | — |
| PNG write failure | Log error, continue to CSV + display | — |
| CSV write failure | Log error, continue to display | — |
| adjustText not installed | Fall back to manual offset placement | — |
| mplcursors not installed | Skip hover tooltips | — |

All error messages are emitted via Python's `logging` module. No unhandled exceptions propagate to the caller. Exit is performed via `sys.exit(code)` for non-recoverable errors.

## Testing Strategy

### Property-Based Tests (Hypothesis)

The project already uses Hypothesis (v6.100.1) with pytest for property-based testing. Each correctness property above maps to one or more Hypothesis test functions.

**Configuration:**
- Minimum 100 examples per property (via `@settings(max_examples=100)`)
- Each test tagged with a comment: `# Feature: portfolio-visualization, Property N: <title>`
- Tests located in `test/test_prop_portfolio_viz_*.py`

**Test file organization:**
- `test/test_prop_portfolio_viz_parsing.py` — Properties 3, 10, 11
- `test/test_prop_portfolio_viz_columns.py` — Properties 1, 2
- `test/test_prop_portfolio_viz_events.py` — Properties 4, 5, 7
- `test/test_prop_portfolio_viz_metrics.py` — Properties 6, 8, 9
- `test/test_prop_portfolio_viz_sort.py` — Property 12

**Key Generators:**
- `valid_date_strategy`: Generates dates within a reasonable range (2020-2030)
- `date_format_strategy`: Randomly formats dates in one of three supported formats
- `numeric_with_formatting_strategy`: Generates floats with random Indian currency formatting
- `column_permutation_strategy`: Generates random orderings of required columns
- `loan_event_strategy`: Generates valid LoanEvent dataclass instances
- `dataframe_strategy`: Generates DataFrames with mix of valid/invalid data

### Unit Tests (Example-Based)

- File not found / corrupt file handling
- Edge case: all rows invalid → exit
- Edge case: zero principal disbursed → growth = 0
- Visual chart properties (marker sizes, colors, line thickness)
- Module importability without side effects
- Console output formatting with Indian currency

### Integration Tests

- End-to-end pipeline with real sample Excel files
- PNG and CSV file generation verification
- Performance test with 1000+ row dataset (< 60 seconds)

### Test Dependencies

All test dependencies are already available in the project:
- `hypothesis` (6.100.1) — property-based testing
- `pytest` (8.2.0) — test runner
- `pandas` — DataFrame generation for test data
- `openpyxl` — writing test Excel files
