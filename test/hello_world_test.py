#!/usr/bin/env python3
"""
Hello World test for openpyxl and pandas.
Creates a simple Excel file with loan data using both libraries.
"""

import openpyxl
import pandas as pd

def create_excel_with_openpyxl():
    """Create an Excel file using openpyxl."""
    print("Creating Excel file with openpyxl...")
    
    # Create a new workbook
    wb = openpyxl.Workbook()
    
    # Create sheet for loan data
    ws = wb.active
    ws.title = "Loan Data"
    
    # Add headers
    headers = ["Loan ID", "Principal", "Interest Rate", "Term (months)", "Monthly Payment"]
    for col, header in enumerate(headers, start=1):
        ws.cell(row=1, column=col, value=header)
    
    # Add some sample loan data
    loans = [
        ["L001", 10000, 5.5, 36, 301.52],
        ["L002", 25000, 4.8, 60, 469.80],
        ["L003", 15000, 6.2, 48, 353.92],
    ]
    
    for row, loan in enumerate(loans, start=2):
        for col, value in enumerate(loan, start=1):
            ws.cell(row=row, column=col, value=value)
    
    # Save the file
    openpyxl_file = "loans_openpyxl.xlsx"
    wb.save(openpyxl_file)
    print(f"✓ Created {openpyxl_file} with openpyxl")
    
    return openpyxl_file

def read_excel_with_pandas():
    """Read and process Excel file with pandas."""
    print("\nReading Excel file with pandas...")
    
    # Read the file created by openpyxl
    df = pd.read_excel("loans_openpyxl.xlsx", engine='openpyxl')
    
    print(f"✓ Read {len(df)} loans from Excel file")
    print("\nLoan Data:")
    print(df.to_string(index=False))
    
    # Calculate some statistics
    print("\nLoan Statistics:")
    print(f"Total Principal: ${df['Principal'].sum():,.2f}")
    print(f"Average Interest Rate: {df['Interest Rate'].mean():.2f}%")
    print(f"Average Monthly Payment: ${df['Monthly Payment'].mean():.2f}")
    
    # Create a new DataFrame with additional calculations
    df['Total Interest'] = df['Monthly Payment'] * df['Term (months)'] - df['Principal']
    df['Total Paid'] = df['Monthly Payment'] * df['Term (months)']
    
    print("\nLoan Calculations (with total interest):")
    print(df[['Loan ID', 'Principal', 'Total Interest', 'Total Paid']].to_string(index=False))
    
    return df

def create_excel_with_pandas(df):
    """Create a new Excel file using pandas."""
    print("\nCreating enhanced Excel file with pandas...")
    
    # Create a new DataFrame with summary
    summary = pd.DataFrame({
        'Metric': ['Total Loans', 'Total Principal', 'Average Interest Rate', 'Average Monthly Payment'],
        'Value': [len(df), f"${df['Principal'].sum():,.2f}", 
                 f"{df['Interest Rate'].mean():.2f}%", f"${df['Monthly Payment'].mean():.2f}"]
    })
    
    # Save to Excel
    pandas_file = "loans_pandas.xlsx"
    with pd.ExcelWriter(pandas_file, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Loan Details', index=False)
        summary.to_excel(writer, sheet_name='Summary', index=False)
    
    print(f"✓ Created {pandas_file} with pandas (2 sheets)")
    
    # Verify file
    print("✓ File contains sheets:", openpyxl.load_workbook(pandas_file).sheetnames)
    
    return pandas_file

def main():
    """Main test function."""
    print("=" * 60)
    print("HELLO WORLD TEST: openpyxl + pandas for Loan Calculator")
    print("=" * 60)
    
    try:
        # Step 1: Create Excel with openpyxl
        openpyxl_file = create_excel_with_openpyxl()
        
        # Step 2: Read and process with pandas
        df = read_excel_with_pandas()
        
        # Step 3: Create enhanced Excel with pandas
        pandas_file = create_excel_with_pandas(df)
        
        print("\n" + "=" * 60)
        print("✅ SUCCESS: Both libraries are working together!")
        print("=" * 60)
        print(f"\nCreated files:")
        print(f"  - {openpyxl_file} (created with openpyxl)")
        print(f"  - {pandas_file} (created with pandas)")
        
        # Clean up test files
        import os
        for file in [openpyxl_file, pandas_file]:
            if os.path.exists(file):
                os.remove(file)
                print(f"  - Cleaned up {file}")
        
        print("\n✅ Test completed successfully!")
        print("Both openpyxl and pandas are ready for your loan calculator project.")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        print("Please check your installation.")
        return 1
    
    return 0

if __name__ == "__main__":
    exit_code = main()
    exit(exit_code)