import mysql.connector
from mysql.connector import Error
import pandas as pd
from config import Config
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DatabaseManager:
    def __init__(self):
        self.connection = None
        self.cursor = None
        
    def connect(self):
        """Establish connection to MySQL database"""
        try:
            self.connection = mysql.connector.connect(
                host=Config.MYSQL_HOST,
                user=Config.MYSQL_USER,
                password=Config.MYSQL_PASSWORD,
                port=Config.MYSQL_PORT
            )
            self.cursor = self.connection.cursor()
            logger.info("Connected to MySQL server successfully")
            return True
        except Error as e:
            logger.error(f"Error connecting to MySQL: {e}")
            return False
    
    def create_database_and_schema(self):
        """Create database and required tables"""
        try:
            # Create database if it doesn't exist
            self.cursor.execute(f"CREATE DATABASE IF NOT EXISTS {Config.MYSQL_DATABASE}")
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Create raw_data table for storing all CSV data
            create_raw_table_query = """
            CREATE TABLE IF NOT EXISTS raw_data (
                id INT AUTO_INCREMENT PRIMARY KEY,
                file_name VARCHAR(255) NOT NULL,
                upload_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                company_name TEXT,
                first_name VARCHAR(255),
                last_name VARCHAR(255),
                email VARCHAR(255),
                mobile VARCHAR(100),
                designation TEXT,
                alternate_email VARCHAR(255),
                alternate_mobile VARCHAR(100),
                country VARCHAR(100),
                add1 TEXT,
                add2 TEXT,
                city VARCHAR(100),
                locality VARCHAR(100),
                landmark TEXT,
                state VARCHAR(100),
                zip VARCHAR(50),
                area_code VARCHAR(100),
                phone VARCHAR(100),
                website TEXT,
                row_hash VARCHAR(64) NOT NULL,
                INDEX idx_file_name (file_name),
                INDEX idx_row_hash (row_hash),
                INDEX idx_email (email),
                INDEX idx_company_name (company_name(255))
            )
            """
            self.cursor.execute(create_raw_table_query)
            
            # Create clean_data table for deduplicated data
            create_clean_table_query = """
            CREATE TABLE IF NOT EXISTS clean_data (
                id INT AUTO_INCREMENT PRIMARY KEY,
                original_file VARCHAR(255) NOT NULL,
                transfer_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                company_name TEXT,
                first_name VARCHAR(255),
                last_name VARCHAR(255),
                email VARCHAR(255),
                mobile VARCHAR(100),
                designation TEXT,
                alternate_email VARCHAR(255),
                alternate_mobile VARCHAR(100),
                country VARCHAR(100),
                add1 TEXT,
                add2 TEXT,
                city VARCHAR(100),
                locality VARCHAR(100),
                landmark TEXT,
                state VARCHAR(100),
                zip VARCHAR(50),
                area_code VARCHAR(100),
                phone VARCHAR(100),
                website TEXT,
                row_hash VARCHAR(64) UNIQUE NOT NULL,
                INDEX idx_original_file (original_file),
                INDEX idx_row_hash (row_hash),
                INDEX idx_email (email),
                INDEX idx_company_name (company_name(255))
            )
            """
            self.cursor.execute(create_clean_table_query)
            
            self.connection.commit()
            logger.info("Database and tables created successfully")
            return True
            
        except Error as e:
            logger.error(f"Error creating database/tables: {e}")
            return False
    
    def insert_csv_data(self, file_name, df):
        """Insert CSV data into raw_data table"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Define expected columns
            expected_columns = [
                'company_name', 'first_name', 'last_name', 'email', 'mobile', 
                'designation', 'alternate_email', 'alternate_mobile', 'country', 
                'add1', 'add2', 'city', 'locality', 'landmark', 'state', 
                'zip', 'area_code', 'phone', 'website'
            ]
            
            # Normalize column names (remove spaces, convert to lowercase)
            df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_')
            
            # Create mapping for common variations
            column_mapping = {
                'company': 'company_name',
                'firstname': 'first_name',
                'lastname': 'last_name',
                'alt_email': 'alternate_email',
                'alt_mobile': 'alternate_mobile',
                'address1': 'add1',
                'address2': 'add2',
                'zipcode': 'zip',
                'postal_code': 'zip',
                'phone_number': 'phone'
            }
            
            # Apply column mapping
            df.rename(columns=column_mapping, inplace=True)
            
            # Add missing columns with None values
            for col in expected_columns:
                if col not in df.columns:
                    df[col] = None
            
            # Select only expected columns
            df = df[expected_columns]
            
            insert_query = f"""
            INSERT INTO raw_data (
                file_name, company_name, first_name, last_name, email, mobile,
                designation, alternate_email, alternate_mobile, country, add1, add2,
                city, locality, landmark, state, zip, area_code, phone, website, row_hash
            ) VALUES ({', '.join(['%s'] * 21)})
            """
            
            rows_inserted = 0
            for _, row in df.iterrows():
                # Create hash from row data for duplicate detection
                row_str = ''.join(str(v) if v is not None else '' for v in row.values)
                row_hash = str(hash(row_str))
                
                # Prepare values for insertion
                values = [file_name] + [v if pd.notna(v) else None for v in row.values] + [row_hash]
                
                self.cursor.execute(insert_query, values)
                rows_inserted += 1
            
            self.connection.commit()
            logger.info(f"Inserted {rows_inserted} rows from {file_name}")
            return rows_inserted
            
        except Error as e:
            logger.error(f"Error inserting CSV data: {e}")
            self.connection.rollback()
            return 0
    
    def get_duplicate_count(self):
        """Get count of duplicate records in raw_data"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            query = """
            SELECT COUNT(*) - COUNT(DISTINCT row_hash) as duplicate_count
            FROM raw_data
            """
            self.cursor.execute(query)
            result = self.cursor.fetchone()
            return result[0] if result else 0
            
        except Error as e:
            logger.error(f"Error getting duplicate count: {e}")
            return 0
    
    def debug_raw_data(self):
        """Debug method to check raw_data contents"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Check total count
            self.cursor.execute("SELECT COUNT(*) FROM raw_data")
            total_count = self.cursor.fetchone()[0]
            logger.info(f"Total rows in raw_data: {total_count}")
            
            # Check unique hashes
            self.cursor.execute("SELECT COUNT(DISTINCT row_hash) FROM raw_data")
            unique_count = self.cursor.fetchone()[0]
            logger.info(f"Unique row_hashes in raw_data: {unique_count}")
            
            # Show sample data
            self.cursor.execute("SELECT id, file_name, row_hash, company_name FROM raw_data LIMIT 3")
            sample_data = self.cursor.fetchall()
            logger.info(f"Sample data: {sample_data}")
            
            return total_count, unique_count
            
        except Error as e:
            logger.error(f"Error debugging raw_data: {e}")
            return 0, 0
    
    def transfer_unique_data(self):
        """Transfer unique data from raw_data to clean_data"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Debug: Check raw data before transfer
            self.debug_raw_data()
            
            # Clear existing clean data
            self.cursor.execute("DELETE FROM clean_data")
            
            # Simplified transfer query - get first occurrence of each unique row_hash
            transfer_query = """
            INSERT INTO clean_data (
                original_file, company_name, first_name, last_name, email, mobile,
                designation, alternate_email, alternate_mobile, country, add1, add2,
                city, locality, landmark, state, zip, area_code, phone, website, row_hash
            )
            SELECT 
                file_name, company_name, first_name, last_name, email, mobile,
                designation, alternate_email, alternate_mobile, country, add1, add2,
                city, locality, landmark, state, zip, area_code, phone, website, row_hash
            FROM raw_data r1
            WHERE r1.id = (
                SELECT MIN(r2.id) 
                FROM raw_data r2 
                WHERE r2.row_hash = r1.row_hash
            )
            """
            
            self.cursor.execute(transfer_query)
            transferred_rows = self.cursor.rowcount
            self.connection.commit()
            
            logger.info(f"Transferred {transferred_rows} unique records to clean_data")
            return transferred_rows
            
        except Error as e:
            logger.error(f"Error transferring data: {e}")
            self.connection.rollback()
            return 0
    
    def get_table_stats(self):
        """Get statistics for both tables"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Raw data count
            self.cursor.execute("SELECT COUNT(*) FROM raw_data")
            raw_count = self.cursor.fetchone()[0]
            
            # Clean data count
            self.cursor.execute("SELECT COUNT(*) FROM clean_data")
            clean_count = self.cursor.fetchone()[0]
            
            # Unique files count
            self.cursor.execute("SELECT COUNT(DISTINCT file_name) FROM raw_data")
            files_count = self.cursor.fetchone()[0]
            
            return {
                'raw_records': raw_count,
                'clean_records': clean_count,
                'files_uploaded': files_count,
                'duplicates_removed': raw_count - clean_count
            }
            
        except Error as e:
            logger.error(f"Error getting table stats: {e}")
            return {'raw_records': 0, 'clean_records': 0, 'files_uploaded': 0, 'duplicates_removed': 0}
    
    def close_connection(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
        logger.info("Database connection closed")
