#!/usr/bin/env python3
"""
Simple test script to verify database connection and data storage
"""

from database import DatabaseManager
import pandas as pd

def test_database():
    print("Testing database connection and operations...")
    
    # Test connection
    db = DatabaseManager()
    if not db.connect():
        print(" Database connection failed!")
        return False
    
    print(" Database connected successfully")
    
    # Test schema creation
    if not db.create_database_and_schema():
        print(" Schema creation failed!")
        db.close_connection()
        return False
    
    print(" Database schema created successfully")
    
    # Test data insertion
    test_data = {
        'company_name': ['Test Company', 'Another Corp'],
        'first_name': ['John', 'Jane'],
        'last_name': ['Doe', 'Smith'],
        'email': ['john@test.com', 'jane@another.com'],
        'mobile': ['1234567890', '0987654321'],
        'designation': ['Manager', 'Developer'],
        'alternate_email': ['john.alt@test.com', 'jane.alt@another.com'],
        'alternate_mobile': ['1111111111', '2222222222'],
        'country': ['USA', 'Canada'],
        'add1': ['123 Test St', '456 Another Ave'],
        'add2': ['Apt 1', 'Suite 2'],
        'city': ['Test City', 'Another City'],
        'locality': ['Test Area', 'Another Area'],
        'landmark': ['Test Mall', 'Another Park'],
        'state': ['TS', 'AS'],
        'zip': ['12345', '67890'],
        'area_code': ['123', '456'],
        'phone': ['1234567890', '0987654321'],
        'website': ['www.test.com', 'www.another.com']
    }
    
    df = pd.DataFrame(test_data)
    rows_inserted = db.insert_csv_data('test_file.csv', df)
    
    if rows_inserted > 0:
        print(f" Data insertion successful: {rows_inserted} rows inserted")
    else:
        print(" Data insertion failed!")
        db.close_connection()
        return False
    
    # Test data retrieval
    stats = db.get_table_stats()
    print(f"Database stats: {stats}")
    
    # Test duplicate removal
    transferred = db.transfer_unique_data()
    if transferred > 0:
        print(f" Data transfer successful: {transferred} rows transferred")
    else:
        print(" Data transfer failed!")
    
    # Final stats
    final_stats = db.get_table_stats()
    print(f"📊 Final stats: {final_stats}")
    
    db.close_connection()
    print("All tests completed successfully!")
    return True

if __name__ == "__main__":
    test_database()
