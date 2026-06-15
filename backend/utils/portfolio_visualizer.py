"""
Portfolio Visualization Module for the Loan Management System.

Reads a Monthly Projection Report Excel workbook, computes summary financial
metrics, and produces an interactive matplotlib chart showing portfolio value
evolution over time with annotated loan events.

This module can be imported without executing visualization logic. All
processing is triggered explicitly through the main() entry point or
individual function calls.

Dependencies:
    Required: pandas, matplotlib, openpyxl, sys, logging, dataclasses
    Optional: adjustText (smart annotation placement),
              mplcursors (hover tooltips on chart markers)
"""

import sys
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Tuple

import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.figure
import matplotlib.ticker
import openpyxl  # noqa: F401 — ensures openpyxl is available as pandas engine

# ---------------------------------------------------------------------------
# Logging Configuration
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

if not logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setLevel(logging.DEBUG)
    _formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    _handler.setFormatter(_formatter)
    logger.addHandler(_handler)

# ---------------------------------------------------------------------------
# Optional Dependency Imports
# ---------------------------------------------------------------------------

HAS_ADJUSTTEXT: bool = False
try:
    import adjustText  # noqa: F401
    HAS_ADJUSTTEXT = True
    logger.debug("adjustText library is available — smart annotation placement enabled.")
except ImportError:
    HAS_ADJUSTTEXT = False
    logger.debug("adjustText library not found — falling back to manual offset placement.")

HAS_MPLCURSORS: bool = False
try:
    import mplcursors  # noqa: F401
    HAS_MPLCURSORS = True
    logger.debug("mplcursors library is available — hover tooltips enabled.")
except ImportError:
    HAS_MPLCURSORS = False
    logger.debug("mplcursors library not found — hover tooltips disabled.")

# ---------------------------------------------------------------------------
# Data Classes
# ---------------------------------------------------------------------------


@dataclass
class LoanEvent:
    """Represents a single loan event (disbursement or repayment)."""

    date: datetime
    amount: float  # Principal Change value
    event_type: str  # "DISBURSEMENT" or "REPAYMENT"
    closing_balance: float  # Balance after event


@dataclass
class SummaryMetrics:
    """Computed summary financial metrics for the portfolio."""

    total_principal_disbursed: float
    total_loan_events: int
    current_portfolio_value: float
    total_interest_earned: float
    portfolio_growth_percentage: float


@dataclass
class ChartData:
    """Prepared data structures for chart rendering."""

    dates: List[datetime]
    values: List[float]
    event_dates: List[datetime]
    event_opening_balances: List[float]
    event_closing_balances: List[float]
    event_types: List[str]


# ---------------------------------------------------------------------------
# Input Layer
# ---------------------------------------------------------------------------


def read_report(file_path: str) -> pd.DataFrame:
    """Read a Monthly Projection Report Excel file and return a raw DataFrame.

    Reads the first sheet of the Excel workbook using pandas with the openpyxl
    engine. On any failure (file not found, invalid Excel format, or other I/O
    errors), logs the error with the file path and exits with status code 1.

    Args:
        file_path: Path to the Excel workbook (.xlsx).

    Returns:
        A pandas DataFrame containing the raw data from the first sheet.
    """
    try:
        df = pd.read_excel(file_path, engine="openpyxl")
        logger.info("Successfully read report from: %s", file_path)
        return df
    except FileNotFoundError:
        logger.error("File not found: %s", file_path)
        sys.exit(1)
    except Exception as e:
        logger.error("Failed to read Excel file '%s': %s", file_path, e)
        sys.exit(1)


def resolve_columns(df: pd.DataFrame, required_columns: List[str]) -> Dict[str, str]:
    """Map logical column names to actual DataFrame column names.

    Performs case-insensitive, whitespace-normalized matching between the
    required logical column names and the actual column headers present in
    the DataFrame. This ensures the script works regardless of column
    position or minor formatting variations in headers.

    Args:
        df: The DataFrame whose columns should be resolved.
        required_columns: List of logical column names to find (e.g.,
            ["Start Date", "End Date", "Opening Balance", ...]).

    Returns:
        A dict mapping each logical column name (as provided in
        required_columns) to its actual column name in the DataFrame.

    Exits:
        Logs an error naming ALL missing columns and calls sys.exit(1)
        if any required column cannot be matched.
    """
    # Build a lookup from normalized actual column names to their original form
    actual_columns = df.columns.tolist()
    normalized_actual: Dict[str, str] = {}
    for col in actual_columns:
        normalized_key = str(col).strip().lower()
        normalized_actual[normalized_key] = col

    # Match each required column against the normalized lookup
    column_map: Dict[str, str] = {}
    missing_columns: List[str] = []

    for logical_name in required_columns:
        normalized_logical = logical_name.strip().lower()
        if normalized_logical in normalized_actual:
            column_map[logical_name] = normalized_actual[normalized_logical]
        else:
            missing_columns.append(logical_name)

    # If any columns are missing, log all of them and exit
    if missing_columns:
        missing_names = ", ".join(missing_columns)
        logger.error(
            "Missing required columns in report: %s", missing_names
        )
        sys.exit(1)

    logger.debug("Column resolution successful: %s", column_map)
    return column_map


def parse_dates(series: pd.Series) -> Tuple[pd.Series, List[int]]:
    """Parse a pandas Series into datetime objects with day-first interpretation.

    Supports YYYY-MM-DD, DD-MM-YYYY, and DD/MM/YYYY date formats. Uses
    day-first interpretation when the format is ambiguous (e.g., 01-02-2023
    is interpreted as 1st February 2023).

    This is a pure function — it does not log or exit. The caller is
    responsible for logging warnings about excluded rows.

    Args:
        series: A pandas Series containing date values as strings or
            other types that pd.to_datetime can attempt to parse.

    Returns:
        A tuple of:
            - parsed_series: A pandas Series of datetime64[ns] values, with
              NaT for any values that could not be parsed.
            - excluded_indices: A list of integer row indices where parsing
              produced NaT (unparseable values).
    """
    parsed = pd.to_datetime(series, dayfirst=True, format="mixed", errors="coerce")
    nat_mask = parsed.isna()
    excluded_indices = series.index[nat_mask].tolist()
    return parsed, excluded_indices


def parse_numeric(series: pd.Series) -> Tuple[pd.Series, List[int]]:
    """Strip formatting characters and parse a Series as float64.

    Strips currency symbols (₹, $, €, £), commas, and whitespace from
    string representations before parsing as numeric values. Values that
    are already numeric (int, float) are passed through without string
    processing.

    This is a pure function — it does not log or exit. The caller
    (validate_and_clean) is responsible for logging warnings about excluded
    rows.

    Args:
        series: A pandas Series containing numeric values that may include
            formatting characters such as currency symbols, commas, or
            whitespace.

    Returns:
        A tuple of:
            - parsed_series: A pandas Series of float64 values, with NaN for
              any values that could not be parsed after stripping.
            - excluded_indices: A list of integer row indices where parsing
              failed (resulted in NaN after coercion).
    """
    import re

    def _strip_formatting(value):
        """Remove currency symbols, commas, and whitespace from a value."""
        if pd.isna(value):
            return value
        if isinstance(value, (int, float)):
            return value
        # Convert to string and strip currency symbols, commas, whitespace
        s = str(value)
        s = re.sub(r'[₹$€£,\s]', '', s)
        return s

    stripped = series.map(_strip_formatting)
    parsed = pd.to_numeric(stripped, errors="coerce")
    parsed = parsed.astype("float64")
    nan_mask = parsed.isna()
    excluded_indices = series.index[nan_mask].tolist()
    return parsed, excluded_indices


def validate_and_clean(df: pd.DataFrame, column_map: Dict[str, str]) -> pd.DataFrame:
    """Orchestrate date and numeric parsing, exclude invalid rows, sort by End Date.

    Applies parse_dates to date columns and parse_numeric to numeric columns
    using the column_map to resolve logical names to actual column names.
    Rows with any NaT or NaN in required columns are excluded. The result is
    sorted by End Date in ascending chronological order.

    Args:
        df: The raw DataFrame read from the report.
        column_map: A dict mapping logical column names (e.g., "End Date")
            to actual column names in the DataFrame (from resolve_columns).

    Returns:
        A cleaned, sorted DataFrame with all required columns parsed into
        their correct types.

    Exits:
        Logs an error and calls sys.exit(1) if no valid rows remain after
        filtering.
    """
    # Track all excluded row indices across parsing steps
    all_excluded: List[int] = []

    # --- Parse date columns ---
    date_columns = ["Start Date", "End Date"]
    for logical_name in date_columns:
        actual_col = column_map[logical_name]
        parsed_series, excluded = parse_dates(df[actual_col])
        df[actual_col] = parsed_series
        if excluded:
            logger.warning(
                "Excluded rows with unparseable dates in column '%s': %s",
                logical_name, excluded
            )
            all_excluded.extend(excluded)

    # --- Parse numeric columns ---
    numeric_columns = [
        "Opening Balance",
        "Principal Change",
        "Balance After Event",
        "Days",
        "Interest Accrued",
        "Closing Balance",
    ]
    for logical_name in numeric_columns:
        actual_col = column_map[logical_name]
        parsed_series, excluded = parse_numeric(df[actual_col])
        df[actual_col] = parsed_series
        if excluded:
            logger.warning(
                "Excluded rows with unparseable numeric values in column '%s': %s",
                logical_name, excluded
            )
            all_excluded.extend(excluded)

    # --- Log summary of all excluded rows ---
    if all_excluded:
        unique_excluded = sorted(set(all_excluded))
        logger.warning(
            "Total rows excluded due to invalid data: %d (row indices: %s)",
            len(unique_excluded), unique_excluded
        )

    # --- Drop rows with any NaT/NaN in required columns ---
    required_actual_cols = [
        column_map[col] for col in date_columns + numeric_columns
    ]
    df_clean = df.dropna(subset=required_actual_cols).copy()

    # --- Exit if no valid rows remain ---
    if df_clean.empty:
        logger.error("No valid data remains after filtering invalid rows. Exiting.")
        sys.exit(1)

    # --- Sort by End Date ascending ---
    end_date_col = column_map["End Date"]
    df_clean = df_clean.sort_values(by=end_date_col, ascending=True).reset_index(drop=True)

    logger.info(
        "Validation complete: %d valid rows retained, sorted by End Date.",
        len(df_clean)
    )
    return df_clean


# ---------------------------------------------------------------------------
# Processing Layer
# ---------------------------------------------------------------------------


def format_indian_currency(amount: float) -> str:
    """Format a numeric amount using Indian thousand separators with ₹ prefix.

    Indian numbering groups the last three digits together, then subsequent
    groups of two digits each, separated by commas. The result is prefixed
    with the ₹ symbol and always displays exactly 2 decimal places.

    Args:
        amount: The numeric value to format. Can be positive, negative, or zero.

    Returns:
        A string formatted with ₹ prefix and Indian thousand separators.

    Examples:
        >>> format_indian_currency(425000.50)
        '₹4,25,000.50'
        >>> format_indian_currency(1000)
        '₹1,000.00'
        >>> format_indian_currency(1234567.89)
        '₹12,34,567.89'
        >>> format_indian_currency(-5000.00)
        '-₹5,000.00'
        >>> format_indian_currency(0)
        '₹0.00'
    """
    # Handle negative numbers
    negative = amount < 0
    amount = abs(amount)

    # Split into integer and decimal parts, always 2 decimal places
    integer_part = int(amount)
    decimal_part = round(amount - integer_part, 2)
    decimal_str = f"{decimal_part:.2f}"[1:]  # ".50" portion (includes the dot)

    # Format integer part with Indian grouping
    int_str = str(integer_part)

    if len(int_str) <= 3:
        formatted_int = int_str
    else:
        # Last 3 digits form the first group
        last_three = int_str[-3:]
        remaining = int_str[:-3]

        # Group remaining digits in pairs from the right
        groups = []
        while len(remaining) > 2:
            groups.append(remaining[-2:])
            remaining = remaining[:-2]
        if remaining:
            groups.append(remaining)

        # Reverse to get left-to-right order and join
        groups.reverse()
        formatted_int = ",".join(groups) + "," + last_three

    # Assemble the final string
    result = f"₹{formatted_int}{decimal_str}"
    if negative:
        result = f"-{result}"

    return result


def format_annotation(event: LoanEvent) -> str:
    """Format a loan event annotation string for chart display.

    Produces a two-line string containing the event date in DD-MMM-YYYY format
    (e.g., "01-Jan-2024") and the event amount in Indian currency format
    (e.g., "₹4,25,000.00").

    This is a pure function — no side effects.

    Args:
        event: A LoanEvent instance with a valid date and numeric amount.

    Returns:
        A formatted annotation string in the form "{date}\\n{amount}".

    Examples:
        >>> from datetime import datetime
        >>> event = LoanEvent(date=datetime(2024, 1, 1), amount=425000.50,
        ...                   event_type="DISBURSEMENT", closing_balance=425000.50)
        >>> format_annotation(event)
        '01-Jan-2024\\n₹4,25,000.50'
    """
    date_str = event.date.strftime("%d-%b-%Y")
    amount_str = format_indian_currency(event.amount)
    return f"{date_str}\n{amount_str}"


def build_chart_data(df: pd.DataFrame, events: List[LoanEvent]) -> ChartData:
    """Prepare data structures for chart rendering with dual points at event dates.

    For each row in the DataFrame (sorted by End Date ascending):
    - Non-event rows contribute a single data point: (End Date, Closing Balance).
    - Event rows contribute TWO data points: (End Date, Opening Balance) followed
      by (End Date, Closing Balance), creating the vertical jump visual.

    Also builds parallel lists of event metadata for marker/annotation rendering.

    This is a pure function — no logging or exit.

    Args:
        df: A validated, cleaned DataFrame sorted by End Date ascending.
            Expected columns: "End Date", "Opening Balance", "Closing Balance",
            "Principal Change".
        events: A list of LoanEvent instances identified from the data.

    Returns:
        A ChartData dataclass instance with all prepared data structures.
    """
    dates: List[datetime] = []
    values: List[float] = []
    event_dates: List[datetime] = []
    event_opening_balances: List[float] = []
    event_closing_balances: List[float] = []
    event_types: List[str] = []

    # Build a set of event dates for quick lookup
    event_date_set = {e.date for e in events}

    # Build a mapping from event date to event for metadata extraction
    # If multiple events on same date, use the last one (data is sorted)
    event_by_date: Dict[datetime, LoanEvent] = {}
    for e in events:
        event_by_date[e.date] = e

    for _, row in df.iterrows():
        end_date = row["End Date"]
        opening_balance = float(row["Opening Balance"])
        closing_balance = float(row["Closing Balance"])

        if end_date in event_date_set:
            # Event row: add dual data points (Opening Balance, then Closing Balance)
            dates.append(end_date)
            values.append(opening_balance)
            dates.append(end_date)
            values.append(closing_balance)

            # Populate event metadata
            event = event_by_date[end_date]
            event_dates.append(end_date)
            event_opening_balances.append(opening_balance)
            event_closing_balances.append(closing_balance)
            event_types.append(event.event_type)
        else:
            # Non-event row: single data point
            dates.append(end_date)
            values.append(closing_balance)

    return ChartData(
        dates=dates,
        values=values,
        event_dates=event_dates,
        event_opening_balances=event_opening_balances,
        event_closing_balances=event_closing_balances,
        event_types=event_types,
    )


def generate_chart(chart_data: ChartData, events: List[LoanEvent]) -> matplotlib.figure.Figure:
    """Create the matplotlib figure with all visual elements for portfolio visualization.

    Renders a portfolio growth timeline chart with:
    - Continuous solid line showing portfolio value evolution
    - Colored markers at loan event points (green for disbursements, red for repayments)
    - Vertical line segments showing the financial impact of each event
    - Annotations with event date and amount
    - Indian currency formatted Y-axis
    - Optional smart annotation placement (adjustText) and hover tooltips (mplcursors)

    Args:
        chart_data: A ChartData instance with prepared data structures for rendering.
        events: A list of LoanEvent instances for annotation generation.

    Returns:
        A matplotlib Figure object ready for saving or display. Does NOT call plt.show().
    """
    fig, ax = plt.subplots(figsize=(14, 8))

    # --- Main portfolio line ---
    ax.plot(
        chart_data.dates,
        chart_data.values,
        color="steelblue",
        linewidth=2,
        marker="o",
        markersize=4,
        label="Portfolio Value",
        zorder=2,
    )

    # --- Event markers and vertical lines ---
    annotation_x_positions = []
    annotation_y_positions = []

    # Track scatter artists for mplcursors tooltips
    event_scatter_artists = []

    # Track which legend labels have been added to avoid duplicates
    _labels_added = set()

    for i, (date, opening, closing, etype) in enumerate(zip(
        chart_data.event_dates,
        chart_data.event_opening_balances,
        chart_data.event_closing_balances,
        chart_data.event_types,
    )):
        # Draw vertical line segment from Opening Balance to Closing Balance
        ax.plot(
            [date, date],
            [opening, closing],
            color="gray",
            linewidth=1.5,
            linestyle="--",
            zorder=3,
        )

        # Plot colored marker at closing balance
        if etype == "DISBURSEMENT":
            lbl = "Disbursement" if "Disbursement" not in _labels_added else None
            scatter = ax.scatter(
                [date],
                [closing],
                color="green",
                marker="^",
                s=100,  # 10pt marker (s is area in points^2, 10^2=100)
                zorder=5,
                label=lbl,
            )
            _labels_added.add("Disbursement")
        else:  # REPAYMENT
            lbl = "Repayment" if "Repayment" not in _labels_added else None
            scatter = ax.scatter(
                [date],
                [closing],
                color="red",
                marker="v",
                s=100,  # 10pt marker
                zorder=5,
                label=lbl,
            )
            _labels_added.add("Repayment")
        event_scatter_artists.append(scatter)

        # Prepare annotation data
        annotation_x_positions.append(date)
        annotation_y_positions.append(closing)

    # --- Annotations ---
    # Build annotation text for each event
    event_annotation_texts = []
    for event in events:
        event_annotation_texts.append(format_annotation(event))

    if HAS_ADJUSTTEXT:
        # Use adjustText for smart annotation placement
        import adjustText as at

        texts = []
        for j, (x_pos, y_pos, txt) in enumerate(zip(
            annotation_x_positions, annotation_y_positions, event_annotation_texts
        )):
            t = ax.annotate(
                txt,
                xy=(x_pos, y_pos),
                fontsize=8,
                ha="center",
                va="bottom",
            )
            texts.append(t)

        try:
            at.adjust_text(texts, ax=ax)
        except Exception:
            # If adjustText fails for any reason, annotations are already placed
            logger.debug("adjustText adjustment failed; using default positions.")
    else:
        # Fallback: alternating offset placement
        for j, (x_pos, y_pos, txt) in enumerate(zip(
            annotation_x_positions, annotation_y_positions, event_annotation_texts
        )):
            # Alternate offset direction: odd indices go below, even go above
            offset_y = 20 if j % 2 == 0 else -30
            ax.annotate(
                txt,
                xy=(x_pos, y_pos),
                xytext=(0, offset_y),
                textcoords="offset points",
                fontsize=8,
                ha="center",
                va="bottom" if offset_y > 0 else "top",
                arrowprops=dict(arrowstyle="->", color="gray", lw=0.5),
            )

    # --- X-axis formatting ---
    plt.xticks(rotation=45, ha="right")
    ax.set_xlabel("Portfolio Date")

    # --- Y-axis formatting with Indian currency ---
    ax.yaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(lambda x, p: format_indian_currency(x))
    )
    ax.set_ylabel("Outstanding Portfolio Value (₹)")

    # --- Grid ---
    ax.grid(True, alpha=0.3)

    # --- Title ---
    ax.set_title("Borrower Portfolio Growth Timeline")

    # --- Legend (deduplicated) ---
    handles, labels = ax.get_legend_handles_labels()
    by_label = dict(zip(labels, handles))
    if by_label:
        ax.legend(by_label.values(), by_label.keys(), loc="upper left")

    # --- mplcursors hover tooltips ---
    if HAS_MPLCURSORS and event_scatter_artists:
        try:
            import mplcursors as mc

            for idx, scatter_artist in enumerate(event_scatter_artists):
                cursor = mc.cursor(scatter_artist, hover=True)

                # Capture event info in closure
                event = events[idx] if idx < len(events) else None

                @cursor.connect("add")
                def on_add(sel, ev=event):
                    if ev is not None:
                        sel.annotation.set_text(
                            f"{ev.event_type}\n"
                            f"{ev.date.strftime('%d-%b-%Y')}\n"
                            f"{format_indian_currency(ev.amount)}"
                        )
        except Exception:
            logger.debug("mplcursors setup failed; hover tooltips disabled.")

    # --- Layout ---
    plt.tight_layout()

    return fig


def identify_events(df: pd.DataFrame) -> List[LoanEvent]:
    """Identify loan events from a validated DataFrame.

    Scans for rows where the Principal Change column is non-zero and
    classifies each as a DISBURSEMENT or REPAYMENT based on case-insensitive
    matching of the Event Type column. Rows with unrecognized event types are
    excluded with a logged warning.

    Args:
        df: A validated and cleaned DataFrame (output of validate_and_clean)
            with columns "End Date", "Principal Change", "Event Type", and
            "Closing Balance" already parsed into their correct types.

    Returns:
        A list of LoanEvent instances for all valid events found.
    """
    VALID_EVENT_TYPES = {"DISBURSEMENT", "REPAYMENT"}

    events: List[LoanEvent] = []

    # Filter rows where Principal Change is non-zero
    event_rows = df[df["Principal Change"] != 0]

    for idx, row in event_rows.iterrows():
        raw_event_type = str(row["Event Type"]).strip()
        normalized_event_type = raw_event_type.upper()

        if normalized_event_type not in VALID_EVENT_TYPES:
            logger.warning(
                "Unrecognized Event Type '%s' at row %s — excluding from event annotations.",
                raw_event_type, idx
            )
            continue

        event = LoanEvent(
            date=row["End Date"],
            amount=row["Principal Change"],
            event_type=normalized_event_type,
            closing_balance=row["Closing Balance"],
        )
        events.append(event)

    logger.info("Identified %d loan events.", len(events))
    return events


def save_outputs(fig: matplotlib.figure.Figure, metrics: SummaryMetrics) -> None:
    """Save the portfolio chart as PNG and summary metrics as CSV.

    Attempts to save the matplotlib figure as a PNG file and the computed
    summary metrics as a CSV file. Each operation is independent — if one
    fails, the other is still attempted. Failures are logged but do not
    raise exceptions or halt execution.

    Args:
        fig: A matplotlib Figure object containing the rendered chart.
        metrics: A SummaryMetrics dataclass instance with computed values.

    Returns:
        None. This function is purely for side effects (file I/O).
    """
    # --- Save PNG ---
    try:
        fig.savefig("borrower_portfolio_growth.png", dpi=150, bbox_inches="tight")
        logger.info("Chart saved as borrower_portfolio_growth.png")
    except Exception as e:
        logger.error("Failed to save PNG file 'borrower_portfolio_growth.png': %s", e)

    # --- Save CSV ---
    try:
        header = (
            "Total Principal Disbursed,"
            "Total Loan Events,"
            "Current Portfolio Value,"
            "Total Interest Earned,"
            "Portfolio Growth Percentage"
        )
        data_row = (
            f"{metrics.total_principal_disbursed},"
            f"{metrics.total_loan_events},"
            f"{metrics.current_portfolio_value},"
            f"{metrics.total_interest_earned},"
            f"{metrics.portfolio_growth_percentage}"
        )
        with open("borrower_portfolio_summary.csv", "w", newline="") as f:
            f.write(header + "\n")
            f.write(data_row + "\n")
        logger.info("Summary metrics saved as borrower_portfolio_summary.csv")
    except Exception as e:
        logger.error("Failed to save CSV file 'borrower_portfolio_summary.csv': %s", e)


def compute_metrics(df: pd.DataFrame) -> SummaryMetrics:
    """Compute summary financial metrics from a validated DataFrame.

    The input DataFrame must have been cleaned and sorted by End Date ascending
    (i.e., output from validate_and_clean). Uses the "Principal Change" and
    "Closing Balance" columns to derive all metrics.

    Args:
        df: A cleaned, sorted DataFrame with numeric "Principal Change" and
            "Closing Balance" columns.

    Returns:
        A SummaryMetrics dataclass instance with all computed values rounded
        to 2 decimal places (except total_loan_events which is an integer).
    """
    # Total Principal Disbursed: sum of all Principal Change values
    total_principal_disbursed = round(float(df["Principal Change"].sum()), 2)

    # Total Loan Events: count of records where Principal Change != 0
    total_loan_events = int((df["Principal Change"] != 0).sum())

    # Current Portfolio Value: Closing Balance of last chronological record
    current_portfolio_value = round(float(df["Closing Balance"].iloc[-1]), 2)

    # Total Interest Earned: Current Portfolio Value - Total Principal Disbursed
    total_interest_earned = round(current_portfolio_value - total_principal_disbursed, 2)

    # Portfolio Growth Percentage: with division-by-zero guard
    if total_principal_disbursed == 0:
        portfolio_growth_percentage = 0.0
    else:
        portfolio_growth_percentage = round(
            ((current_portfolio_value - total_principal_disbursed) / total_principal_disbursed) * 100,
            2
        )

    logger.info(
        "Metrics computed — Principal: %.2f, Events: %d, Value: %.2f, "
        "Interest: %.2f, Growth: %.2f%%",
        total_principal_disbursed, total_loan_events, current_portfolio_value,
        total_interest_earned, portfolio_growth_percentage
    )

    return SummaryMetrics(
        total_principal_disbursed=total_principal_disbursed,
        total_loan_events=total_loan_events,
        current_portfolio_value=current_portfolio_value,
        total_interest_earned=total_interest_earned,
        portfolio_growth_percentage=portfolio_growth_percentage,
    )

# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------


def main(file_path: str) -> None:
    """Orchestrate the full portfolio visualization pipeline.

    Reads a Monthly Projection Report Excel file, resolves columns, validates
    and cleans data, identifies loan events, computes summary metrics, prints
    them to the console, generates an interactive chart, saves outputs (PNG
    and CSV), and displays the chart interactively.

    Each pipeline stage handles its own errors internally (logging and exiting
    on non-recoverable failures). This function does not return a value or
    raise exceptions.

    Args:
        file_path: Path to the Monthly Projection Report Excel workbook.
    """
    # 1. Read the raw report
    df = read_report(file_path)

    # 2. Define required columns
    REQUIRED_COLUMNS = [
        "Start Date",
        "End Date",
        "Opening Balance",
        "Principal Change",
        "Balance After Event",
        "Days",
        "Interest Accrued",
        "Closing Balance",
        "Event Type",
    ]

    # 3. Resolve column names (case-insensitive, whitespace-normalized)
    column_map = resolve_columns(df, REQUIRED_COLUMNS)

    # 4. Validate, clean, and sort the data
    df_clean = validate_and_clean(df, column_map)

    # 5. Identify loan events
    events = identify_events(df_clean)

    # 6. Compute summary metrics
    metrics = compute_metrics(df_clean)

    # 7. Print metrics to console using Indian currency formatting
    logger.info("=" * 60)
    logger.info("PORTFOLIO SUMMARY METRICS")
    logger.info("=" * 60)
    logger.info("  Total Principal Disbursed : %s", format_indian_currency(metrics.total_principal_disbursed))
    logger.info("  Total Loan Events         : %d", metrics.total_loan_events)
    logger.info("  Current Portfolio Value    : %s", format_indian_currency(metrics.current_portfolio_value))
    logger.info("  Total Interest Earned      : %s", format_indian_currency(metrics.total_interest_earned))
    logger.info("  Portfolio Growth %%          : %.2f%%", metrics.portfolio_growth_percentage)
    logger.info("=" * 60)

    # 8. Build chart data
    chart_data = build_chart_data(df_clean, events)

    # 9. Generate chart
    fig = generate_chart(chart_data, events)

    # 10. Save outputs (PNG and CSV)
    save_outputs(fig, metrics)

    # 11. Display the chart interactively
    plt.show()

# ---------------------------------------------------------------------------
# Script Execution
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python portfolio_visualizer.py <path_to_report.xlsx>")
        sys.exit(1)

    main(sys.argv[1])
