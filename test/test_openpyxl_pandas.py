#!/usr/bin/env python3
"""
Test script to verify if openpyxl and pandas are working correctly.
"""

import sys

def test_openpyxl():
    """Test openpyxl installation and basic functionality."""
    try:
        import openpyxl
        print(f"✓ openpyxl version: {openpyxl.__version__}")
        
        # Create a simple workbook
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Test Sheet"
        ws["A1"] = "Hello"
        ws["B1"] = "World"
        
        # Save and load
        test_file = "test_openpyxl.xlsx"
        wb.save(test_file)
        
        wb2 = openpyxl.load_workbook(test_file)
        ws2 = wb2.active
        value_a1 = ws2["A1"].value
        value_b1 = ws2["B1"].value
        
        # Clean up
        import os
        if os.path.exists(test_file):
            os.remove(test_file)
            
        if value_a1 == "Hello" and value_b1 == "World":
            print("✓ openpyxl basic operations working")
            return True
        else:
            print("✗ openpyxl operations failed")
            return False
            
    except Exception as e:
        print(f"✗ openpyxl error: {e}")
        return False

def test_pandas():
    """Test pandas installation and basic functionality."""
    try:
        import pandas as pd
        print(f"✓ pandas version: {pd.__version__}")
        
        # Create a simple DataFrame
        data = {'Name': ['Alice', 'Bob', 'Charlie'],
                'Age': [25, 30, 35],
                'City': ['NYC', 'LA', 'Chicago']}
        df = pd.DataFrame(data)
        
        print(f"✓ Created DataFrame with {len(df)} rows")
        print(f"  Columns: {list(df.columns)}")
        
        # Test basic operations
        mean_age = df['Age'].mean()
        print(f"✓ Mean age: {mean_age}")
        
        # Test Excel I/O with openpyxl engine
        test_file = "test_pandas.xlsx"
        df.to_excel(test_file, index=False, engine='openpyxl')
        
        df_read = pd.read_excel(test_file, engine='openpyxl')
        
        # Clean up
        import os
        if os.path.exists(test_file):
            os.remove(test_file)
            
        if len(df_read) == 3:
            print("✓ pandas Excel I/O working with openpyxl")
            return True
        else:
            print("✗ pandas Excel I/O failed")
            return False
            
    except Exception as e:
        print(f"✗ pandas error: {e}")
        return False

def main():
    """Run all tests."""
    print("=" * 60)
    print("Testing openpyxl and pandas installations")
    print("=" * 60)
    print()
    
    python_version = sys.version.split()[0]
    print(f"Python version: {python_version}")
    print()
    
    results = []
    
    print("1. Testing openpyxl...")
    results.append(test_openpyxl())
    print()
    
    print("2. Testing pandas...")
    results.append(test_pandas())
    print()
    
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    if all(results):
        print("✅ SUCCESS: Both openpyxl and pandas are working correctly!")
        print("   You can use these libraries for your loan calculator project.")
    else:
        print("❌ FAILURE: Some tests failed.")
        print("   Please check your installation:")
        print("   - Install: pip install openpyxl pandas")
        print("   - Upgrade: pip install --upgrade openpyxl pandas")
    
    return 0 if all(results) else 1

if __name__ == "__main__":
    sys.exit(main())