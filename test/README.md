# Loan Calculator Test Files

This directory contains test files to verify that openpyxl and pandas are working correctly for the Loan Calculator project.

## Test Files

1. **`test_openpyxl_pandas.py`** - Basic installation test script
2. **`hello_world_test.py`** - Complete integration test demonstrating both libraries working together
3. **`requirements.txt`** - Python dependencies for the project

## Installation Verification

Both libraries have been successfully installed:

- **openpyxl**: 3.1.5 ✓
- **pandas**: 3.0.3 ✓
- **Python**: 3.14.5 ✓

## What Was Tested

✅ **openpyxl** functionality:
- Creating Excel workbooks and worksheets
- Writing data to cells
- Saving and loading Excel files

✅ **pandas** functionality:
- Reading Excel files with `openpyxl` engine
- Creating DataFrames from loan data
- Calculating statistics (sum, average)
- Writing DataFrames to Excel with multiple sheets

✅ **Integration** between libraries:
- Creating Excel files with `openpyxl` and reading with `pandas`
- Using `pandas` to process data and save back to Excel with `openpyxl` engine

## Running Tests

```bash
# Run basic test
python test_openpyxl_pandas.py

# Run complete integration test
python hello_world_test.py
```

## Next Steps

The libraries are ready for use in your loan calculator project. You can now:

1. Import `openpyxl` for direct Excel file manipulation
2. Import `pandas` for data analysis and processing
3. Use both together for reading/writing Excel files with data analysis capabilities

## Sample Loan Data Created

The test created sample loan data with:
- Loan ID, Principal, Interest Rate, Term, Monthly Payment
- Calculated total interest and total paid amounts
- Generated summary statistics