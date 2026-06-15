# Requirements Document

## Introduction

This feature adds a Python-based portfolio visualization script to the Loan Management System. The script reads a Monthly Projection Report (Excel file) for a borrower's portfolio and produces an interactive graphical visualization showing portfolio value evolution over time. It also computes and exports summary metrics. The visualization integrates into the existing portfolio-centric lending model without affecting other system functionality.

## Glossary

- **Monthly_Projection_Report**: An Excel workbook containing chronological portfolio records for a borrower, with columns including Start Date, End Date, Opening Balance, Principal Change, Balance After Event, Days, Interest Accrued, Closing Balance, and Event Type.
- **Visualization_Script**: The Python script responsible for reading the Monthly Projection Report, computing summary metrics, and producing the portfolio growth chart.
- **Loan_Event**: A record in the Monthly Projection Report where the Principal Change value is non-zero, representing a fresh loan disbursement or repayment.
- **Outstanding_Portfolio_Value**: The total recoverable value of a borrower's portfolio at a point in time, calculated as Principal Outstanding + Accrued Interest + Capitalized Interest. Represented by the Closing Balance column in the Monthly Projection Report.
- **Portfolio_Growth_Chart**: The interactive matplotlib chart displaying the portfolio value timeline with annotated loan event markers.
- **Summary_Metrics**: A set of computed financial statistics including Total Principal Disbursed, Total Loan Events, Current Portfolio Value, Total Interest Earned, and Portfolio Growth Percentage.
- **Column_Resolver**: The component within the Visualization_Script that identifies required columns by name rather than by hardcoded positional index.
- **Indian_Currency_Format**: Monetary formatting using the ₹ symbol with Indian thousand separators (e.g., ₹4,25,000).

## Requirements

### Requirement 1: Monthly Projection Report Input Handling

**User Story:** As a portfolio manager, I want the script to read a Monthly Projection Report Excel file, so that I can generate visualizations from existing report data.

#### Acceptance Criteria

1. WHEN a valid Monthly Projection Report file path is provided, THE Visualization_Script SHALL read the first sheet of the Excel file using pandas with the openpyxl engine.
2. THE Column_Resolver SHALL identify required columns by matching column header names, regardless of their positional index in the spreadsheet.
3. WHEN a required column (Start Date, End Date, Opening Balance, Principal Change, Balance After Event, Days, Interest Accrued, Closing Balance, Event Type) is missing from the report, THE Visualization_Script SHALL log an error message specifying the missing column name and exit with a non-zero status code without raising an unhandled exception.
4. IF the provided file path does not exist or the file is not a valid Excel workbook, THEN THE Visualization_Script SHALL log an error message that includes the file path and exit with a non-zero status code.
5. WHEN date columns contain values that cannot be parsed as valid dates, THE Visualization_Script SHALL log a warning identifying the affected row indices and exclude those rows from processing.
6. IF all rows are excluded due to invalid date values, THEN THE Visualization_Script SHALL log an error message indicating no valid data remains and exit with a non-zero status code.

### Requirement 2: Loan Event Identification

**User Story:** As a portfolio manager, I want loan events to be automatically identified from the report data, so that disbursements and repayments are highlighted in the visualization.

#### Acceptance Criteria

1. WHEN a record has a Principal Change column value that is non-zero, THE Visualization_Script SHALL classify that record as a Loan_Event.
2. THE Visualization_Script SHALL match the Event Type column value of each Loan_Event against the values "DISBURSEMENT" and "REPAYMENT" using case-insensitive comparison to determine the event classification.
3. THE Visualization_Script SHALL extract the End Date, Principal Change amount, and Event Type for each identified Loan_Event for use in chart annotations.
4. IF a Loan_Event record contains an Event Type value that does not match "DISBURSEMENT" or "REPAYMENT", THEN THE Visualization_Script SHALL log a warning identifying the unrecognized Event Type and exclude that record from event annotation processing.

### Requirement 3: Summary Metrics Computation

**User Story:** As a portfolio manager, I want to see key financial statistics about the borrower's portfolio, so that I can quickly assess portfolio performance without manual calculations.

#### Acceptance Criteria

1. THE Visualization_Script SHALL compute Total Principal Disbursed as the sum of all Principal Change values across all records, rounded to 2 decimal places.
2. THE Visualization_Script SHALL compute Total Loan Events as the count of records where Principal Change is non-zero.
3. THE Visualization_Script SHALL compute Current Portfolio Value as the Closing Balance value of the last chronological record, rounded to 2 decimal places.
4. THE Visualization_Script SHALL compute Total Interest Earned as Current Portfolio Value minus Total Principal Disbursed, rounded to 2 decimal places.
5. THE Visualization_Script SHALL compute Portfolio Growth Percentage as (Current Portfolio Value minus Total Principal Disbursed) divided by Total Principal Disbursed, multiplied by 100, rounded to 2 decimal places.
6. WHEN the report contains at least one record with a parseable End Date and numeric Closing Balance, THE Visualization_Script SHALL display the computed Summary_Metrics to the console in Indian_Currency_Format for monetary values before generating the chart.
7. IF Total Principal Disbursed equals zero, THEN THE Visualization_Script SHALL report Portfolio Growth Percentage as zero to avoid division by zero.
8. IF the dataset contains no valid records after parsing and filtering, THEN THE Visualization_Script SHALL log an error message indicating insufficient data for metrics computation and exit with a non-zero status code.

### Requirement 4: Portfolio Growth Chart Generation

**User Story:** As a portfolio manager, I want an interactive chart showing portfolio value over time with loan events annotated, so that I can visually understand the borrower's financial story.

#### Acceptance Criteria

1. THE Portfolio_Growth_Chart SHALL use the End Date column values as the X-axis representing Portfolio Date.
2. THE Portfolio_Growth_Chart SHALL use the Closing Balance column values as the Y-axis representing Outstanding Portfolio Value.
3. THE Portfolio_Growth_Chart SHALL display a continuous solid line of 2-point thickness connecting all data points in chronological order to show portfolio growth.
4. FOR every Loan_Event date, THE Portfolio_Growth_Chart SHALL render two distinct balance points on the same Portfolio Date: Opening Balance (balance before the Loan_Event) and Closing Balance (balance after application of the Loan_Event).
5. THE Portfolio_Growth_Chart SHALL connect the Opening Balance and Closing Balance using a vertical line segment on the same Portfolio Date to visually represent the financial impact of the Loan_Event.
6. WHEN the Loan_Event is a DISBURSEMENT, the vertical line segment SHALL move upward from Opening Balance to Closing Balance.
7. WHEN the Loan_Event is a REPAYMENT, the vertical line segment SHALL move downward from Opening Balance to Closing Balance.
8. THE Loan_Event marker and annotation SHALL be displayed at the Closing Balance point resulting from the Loan_Event.
9. THE Portfolio_Growth_Chart SHALL represent portfolio growth between consecutive Portfolio Dates using the Closing Balance of the prior Portfolio Date and the Opening Balance of the subsequent Portfolio Date.
10. THE Portfolio_Growth_Chart SHALL place 4-point markers at each data point along the portfolio growth line.
11. WHEN a data point corresponds to a Loan_Event with a DISBURSEMENT event type, THE Portfolio_Growth_Chart SHALL display a green marker of 10-point size with a distinct shape (triangle-up) larger than normal data point markers.
12. WHEN a data point corresponds to a Loan_Event with a REPAYMENT event type, THE Portfolio_Growth_Chart SHALL display a red marker of 10-point size with a distinct shape (triangle-down) larger than normal data point markers.
13. THE Portfolio_Growth_Chart SHALL display an annotation for each Loan_Event marker showing the event date in DD-MMM-YYYY format and the loan amount in Indian_Currency_Format.
14. THE Portfolio_Growth_Chart SHALL auto-reposition annotations to minimize overlap between adjacent annotations using the adjustText library when available, falling back to alternating vertical offset placement.
15. THE Portfolio_Growth_Chart SHALL display a grid for readability.
16. THE Portfolio_Growth_Chart SHALL display date labels on the X-axis rotated at 45 degrees for readability.
17. THE Portfolio_Growth_Chart SHALL format the Y-axis values in Indian_Currency_Format using the ₹ symbol with Indian thousand separators.
18. THE Portfolio_Growth_Chart SHALL display a chart title "Borrower Portfolio Growth Timeline" and axis labels "Portfolio Date" (X-axis) and "Outstanding Portfolio Value (₹)" (Y-axis).
19. IF the dataset contains no valid records for plotting, THEN THE Visualization_Script SHALL log an error and skip chart generation.
20. THE Portfolio_Growth_Chart SHALL use a figure size of 14 inches width by 8 inches height for consistent output.

### Requirement 5: Chart Output and Display

**User Story:** As a portfolio manager, I want the chart to be displayed interactively and saved as an image, so that I can both explore the data and share the visualization.

#### Acceptance Criteria

1. WHEN the chart is generated, THE Visualization_Script SHALL save the Portfolio_Growth_Chart as a PNG file named borrower_portfolio_growth.png in the working directory with a minimum resolution of 150 DPI before displaying the chart interactively.
2. WHEN the chart is saved as a PNG file, THE Visualization_Script SHALL display the Portfolio_Growth_Chart interactively using matplotlib's show function.
3. WHEN the summary metrics are computed, THE Visualization_Script SHALL save the Summary_Metrics to a CSV file named borrower_portfolio_summary.csv in the working directory, containing one header row with metric names (Total Principal Disbursed, Total Loan Events, Current Portfolio Value, Total Interest Earned, Portfolio Growth Percentage) and one data row with the corresponding computed values.
4. IF writing the PNG file fails, THEN THE Visualization_Script SHALL log an error message indicating the file write failure and continue to attempt CSV export and interactive display.
5. IF writing the CSV file fails, THEN THE Visualization_Script SHALL log an error message indicating the file write failure and continue with interactive display only.

### Requirement 6: Code Quality and Integration

**User Story:** As a developer, I want the visualization script to be modular and production-ready, so that it can be reused within the future Portfolio-Centric Lending Management Application.

#### Acceptance Criteria

1. THE Visualization_Script SHALL organize functionality into separate functions for input reading, column validation, event identification, metrics computation, chart generation, and output handling.
2. THE Visualization_Script SHALL use Python's logging module for all informational, warning, and error messages.
3. THE Visualization_Script SHALL depend only on Python 3.8 or later, pandas, matplotlib, and openpyxl as required dependencies.
4. IF the adjustText library is installed, THEN THE Visualization_Script SHALL use it for smart annotation placement; IF adjustText is not installed, THEN THE Visualization_Script SHALL fall back to manual offset placement without raising an ImportError.
5. IF the mplcursors library is installed, THEN THE Visualization_Script SHALL enable hover tooltips on loan event markers; IF mplcursors is not installed, THEN THE Visualization_Script SHALL skip tooltip setup without raising an ImportError.
6. THE Visualization_Script SHALL operate as a standalone module without modifying or depending on any existing backend, frontend, or database components of the Loan Management System.
7. WHILE processing reports with more than 1000 records, THE Visualization_Script SHALL complete execution within 60 seconds without memory errors.
8. THE Visualization_Script SHALL be importable as a Python module without executing visualization logic at import time.

### Requirement 7: Input Data Parsing and Formatting

**User Story:** As a portfolio manager, I want the script to parse the report data correctly regardless of formatting variations, so that it works reliably with real-world reports.

#### Acceptance Criteria

1. THE Visualization_Script SHALL parse date columns into Python datetime objects, supporting the formats YYYY-MM-DD, DD-MM-YYYY, and DD/MM/YYYY, applying day-first interpretation when the format is ambiguous.
2. THE Visualization_Script SHALL parse numeric columns (Opening Balance, Principal Change, Balance After Event, Interest Accrued, Closing Balance) as 64-bit floating-point values.
3. IF numeric columns contain formatting characters including commas, the ₹ symbol, whitespace, or other currency symbols, THEN THE Visualization_Script SHALL strip those characters before parsing the remaining string as a numeric value.
4. THE Visualization_Script SHALL sort all records by End Date in ascending chronological order before generating the chart.
5. IF a numeric column value cannot be parsed as a valid floating-point number after stripping formatting characters, THEN THE Visualization_Script SHALL log a warning identifying the affected row and column, and exclude that row from processing.
