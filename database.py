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
            
            # Create table for storing custom column definitions
            create_columns_table_query = """
            CREATE TABLE IF NOT EXISTS custom_columns (
                id INT AUTO_INCREMENT PRIMARY KEY,
                column_name VARCHAR(255) NOT NULL UNIQUE,
                column_type VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_column_name (column_name)
            )
            """
            self.cursor.execute(create_columns_table_query)
            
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
    
    def get_data_with_search(self, search_term="", limit=10, offset=0):
        """Get data from clean_data table with optional search"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Base query
            base_query = "SELECT * FROM clean_data"
            count_query = "SELECT COUNT(*) FROM clean_data"
            
            # Add search condition if provided
            if search_term:
                search_condition = """
                WHERE company_name LIKE %s OR first_name LIKE %s OR last_name LIKE %s 
                OR email LIKE %s OR mobile LIKE %s OR designation LIKE %s
                OR country LIKE %s OR city LIKE %s OR state LIKE %s
                """
                base_query += search_condition
                count_query += search_condition
                
                search_param = f"%{search_term}%"
                search_params = [search_param] * 9
                
                # Get total count
                self.cursor.execute(count_query, search_params)
                total_count = self.cursor.fetchone()[0]
                
                # Get data with pagination
                data_query = base_query + " ORDER BY id DESC LIMIT %s OFFSET %s"
                self.cursor.execute(data_query, search_params + [limit, offset])
            else:
                # Get total count
                self.cursor.execute(count_query)
                total_count = self.cursor.fetchone()[0]
                
                # Get data with pagination
                data_query = base_query + " ORDER BY id DESC LIMIT %s OFFSET %s"
                self.cursor.execute(data_query, [limit, offset])
            
            # Get column names
            columns = [desc[0] for desc in self.cursor.description]
            
            # Fetch data
            rows = self.cursor.fetchall()
            
            # Convert to list of dictionaries
            data = []
            for row in rows:
                row_dict = {}
                for i, value in enumerate(row):
                    row_dict[columns[i]] = value
                data.append(row_dict)
            
            return {
                'data': data,
                'columns': columns,
                'total_count': total_count,
                'current_count': len(data)
            }
            
        except Error as e:
            logger.error(f"Error getting data: {e}")
            return {'data': [], 'columns': [], 'total_count': 0, 'current_count': 0}
    
    def add_custom_column(self, column_name, column_type):
        """Add a new custom column to both tables"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Validate column type
            valid_types = ['VARCHAR(255)', 'TEXT', 'INT', 'DECIMAL(10,2)', 'DATE', 'TIMESTAMP']
            if column_type not in valid_types:
                return False, f"Invalid column type. Valid types: {', '.join(valid_types)}"
            
            # Check if column already exists
            self.cursor.execute(
                "SELECT column_name FROM custom_columns WHERE column_name = %s",
                (column_name,)
            )
            if self.cursor.fetchone():
                return False, "Column already exists"
            
            # Add column to raw_data table
            alter_raw_query = f"ALTER TABLE raw_data ADD COLUMN `{column_name}` {column_type}"
            self.cursor.execute(alter_raw_query)
            
            # Add column to clean_data table
            alter_clean_query = f"ALTER TABLE clean_data ADD COLUMN `{column_name}` {column_type}"
            self.cursor.execute(alter_clean_query)
            
            # Record in custom_columns table
            insert_column_query = "INSERT INTO custom_columns (column_name, column_type) VALUES (%s, %s)"
            self.cursor.execute(insert_column_query, (column_name, column_type))
            
            self.connection.commit()
            logger.info(f"Added custom column: {column_name} ({column_type})")
            return True, "Column added successfully"
            
        except Error as e:
            logger.error(f"Error adding custom column: {e}")
            self.connection.rollback()
            return False, str(e)
    
    def delete_custom_column(self, column_name):
        """Delete a custom column from both tables"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Check if it's a default column (prevent deletion)
            default_columns = [
                'id', 'original_file', 'transfer_timestamp', 'company_name', 'first_name', 
                'last_name', 'email', 'mobile', 'designation', 'alternate_email', 
                'alternate_mobile', 'country', 'add1', 'add2', 'city', 'locality', 
                'landmark', 'state', 'zip', 'area_code', 'phone', 'website', 'row_hash'
            ]
            
            if column_name in default_columns:
                return False, "Cannot delete default system columns"
            
            # Check if column exists in custom_columns
            self.cursor.execute(
                "SELECT column_name FROM custom_columns WHERE column_name = %s",
                (column_name,)
            )
            if not self.cursor.fetchone():
                return False, "Column not found in custom columns"
            
            # Drop column from raw_data table
            alter_raw_query = f"ALTER TABLE raw_data DROP COLUMN `{column_name}`"
            self.cursor.execute(alter_raw_query)
            
            # Drop column from clean_data table
            alter_clean_query = f"ALTER TABLE clean_data DROP COLUMN `{column_name}`"
            self.cursor.execute(alter_clean_query)
            
            # Remove from custom_columns table
            delete_column_query = "DELETE FROM custom_columns WHERE column_name = %s"
            self.cursor.execute(delete_column_query, (column_name,))
            
            self.connection.commit()
            logger.info(f"Deleted custom column: {column_name}")
            return True, "Column deleted successfully"
            
        except Error as e:
            logger.error(f"Error deleting custom column: {e}")
            self.connection.rollback()
            return False, str(e)
    
    def get_custom_columns(self):
        """Get list of custom columns"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            query = "SELECT column_name, column_type FROM custom_columns ORDER BY created_at"
            self.cursor.execute(query)
            
            columns = []
            for row in self.cursor.fetchall():
                columns.append({
                    'name': row[0],
                    'type': row[1]
                })
            
            return columns
            
        except Error as e:
            logger.error(f"Error getting custom columns: {e}")
            return []
    
    def update_cell_data(self, row_id, column_name, new_value):
        """Update a single cell in the clean_data table"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Validate that the column exists
            self.cursor.execute(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'clean_data' AND COLUMN_NAME = %s",
                (Config.MYSQL_DATABASE, column_name)
            )
            
            if not self.cursor.fetchone():
                return False, "Column does not exist"
            
            # Update the cell
            update_query = f"UPDATE clean_data SET `{column_name}` = %s WHERE id = %s"
            self.cursor.execute(update_query, (new_value, row_id))
            
            if self.cursor.rowcount == 0:
                return False, "Row not found"
            
            self.connection.commit()
            logger.info(f"Updated cell: row {row_id}, column {column_name}")
            return True, "Cell updated successfully"
            
        except Error as e:
            logger.error(f"Error updating cell data: {e}")
            self.connection.rollback()
            return False, str(e)
    
    def update_cell_in_raw_data(self, row_id, column_name, new_value):
        """Update a single cell in the raw_data table based on clean_data row_hash"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # First get the row_hash from clean_data
            self.cursor.execute("SELECT row_hash FROM clean_data WHERE id = %s", (row_id,))
            result = self.cursor.fetchone()
            
            if not result:
                return False, "Row not found in clean_data"
            
            row_hash = result[0]
            
            # Validate that the column exists in raw_data
            self.cursor.execute(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'raw_data' AND COLUMN_NAME = %s",
                (Config.MYSQL_DATABASE, column_name)
            )
            
            if not self.cursor.fetchone():
                return False, "Column does not exist in raw_data"
            
            # Update all rows in raw_data with the same row_hash
            update_query = f"UPDATE raw_data SET `{column_name}` = %s WHERE row_hash = %s"
            self.cursor.execute(update_query, (new_value, row_hash))
            
            rows_updated = self.cursor.rowcount
            self.connection.commit()
            logger.info(f"Updated {rows_updated} rows in raw_data: column {column_name}, row_hash {row_hash}")
            return True, f"Updated {rows_updated} rows in raw_data"
            
        except Error as e:
            logger.error(f"Error updating raw_data: {e}")
            self.connection.rollback()
            return False, str(e)
    
    def get_table_columns(self, table_name):
        """Get columns of a specific table"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            query = """
            SELECT COLUMN_NAME, DATA_TYPE 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
            ORDER BY ORDINAL_POSITION
            """
            self.cursor.execute(query, (Config.MYSQL_DATABASE, table_name))
            
            columns = []
            for row in self.cursor.fetchall():
                columns.append({
                    'name': row[0],
                    'type': row[1]
                })
            
            return columns
            
        except Error as e:
            logger.error(f"Error getting table columns: {e}")
            return []
    
    def check_column_match(self, df_columns, table_name='clean_data'):
        """Check if DataFrame columns match existing table columns"""
        try:
            existing_columns = self.get_table_columns(table_name)
            existing_column_names = [col['name'] for col in existing_columns if col['name'] not in ['id', 'original_file', 'transfer_timestamp', 'row_hash']]
            
            # Normalize DataFrame columns
            df_columns_normalized = [col.strip().lower().replace(' ', '_') for col in df_columns]
            
            # Check if columns match
            missing_in_table = [col for col in df_columns_normalized if col not in existing_column_names]
            extra_in_table = [col for col in existing_column_names if col not in df_columns_normalized]
            
            return {
                'match': len(missing_in_table) == 0 and len(extra_in_table) == 0,
                'missing_in_table': missing_in_table,
                'extra_in_table': extra_in_table,
                'df_columns': df_columns_normalized,
                'table_columns': existing_column_names
            }
            
        except Error as e:
            logger.error(f"Error checking column match: {e}")
            return {'match': False, 'error': str(e)}
    
    def create_dynamic_table(self, table_name, df):
        """Create a new table based on DataFrame structure"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Normalize column names
            df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_')
            
            # Build CREATE TABLE query
            columns_def = [
                "id INT AUTO_INCREMENT PRIMARY KEY",
                "original_file VARCHAR(255) NOT NULL",
                "upload_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP"
            ]
            
            # Add DataFrame columns
            for col in df.columns:
                # Determine column type based on data
                sample_data = df[col].dropna().head(10)
                if len(sample_data) > 0:
                    # Try to determine best data type
                    if sample_data.dtype == 'int64':
                        col_type = "INT"
                    elif sample_data.dtype == 'float64':
                        col_type = "DECIMAL(10,2)"
                    else:
                        # Check if it's a date
                        try:
                            pd.to_datetime(sample_data.iloc[0])
                            col_type = "DATETIME"
                        except:
                            # Default to TEXT for long strings, VARCHAR for short ones
                            max_length = sample_data.astype(str).str.len().max()
                            col_type = "TEXT" if max_length > 255 else "VARCHAR(255)"
                else:
                    col_type = "TEXT"
                
                columns_def.append(f"`{col}` {col_type}")
            
            # Add system columns
            columns_def.extend([
                "row_hash VARCHAR(64) NOT NULL",
                "INDEX idx_original_file (original_file)",
                "INDEX idx_row_hash (row_hash)"
            ])
            
            create_query = f"""
            CREATE TABLE IF NOT EXISTS `{table_name}` (
                {', '.join(columns_def)}
            )
            """
            
            self.cursor.execute(create_query)
            self.connection.commit()
            
            logger.info(f"Created dynamic table: {table_name}")
            return True, f"Created new table '{table_name}' with {len(df.columns)} data columns"
            
        except Error as e:
            logger.error(f"Error creating dynamic table: {e}")
            return False, str(e)
    
    def insert_data_to_table(self, table_name, file_name, df):
        """Insert data into a specific table"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Normalize column names
            df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_')
            
            # Get table columns (excluding system columns)
            table_columns = self.get_table_columns(table_name)
            data_columns = [col['name'] for col in table_columns if col['name'] not in ['id', 'original_file', 'upload_timestamp', 'row_hash']]
            
            # Ensure DataFrame has all required columns
            for col in data_columns:
                if col not in df.columns:
                    df[col] = None
            
            # Select only the columns that exist in the table
            df_filtered = df[data_columns]
            
            # Build insert query
            placeholders = ', '.join(['%s'] * (len(data_columns) + 2))  # +2 for original_file and row_hash
            columns_str = ', '.join([f"`{col}`" for col in data_columns])
            
            insert_query = f"""
            INSERT INTO `{table_name}` (
                original_file, {columns_str}, row_hash
            ) VALUES ({placeholders})
            """
            
            rows_inserted = 0
            for _, row in df_filtered.iterrows():
                # Create hash from row data
                row_str = ''.join(str(v) if v is not None else '' for v in row.values)
                row_hash = str(hash(row_str))
                
                # Prepare values for insertion
                values = [file_name] + [v if pd.notna(v) else None for v in row.values] + [row_hash]
                
                self.cursor.execute(insert_query, values)
                rows_inserted += 1
            
            self.connection.commit()
            logger.info(f"Inserted {rows_inserted} rows into {table_name}")
            return True, f"Inserted {rows_inserted} rows into table '{table_name}'"
            
        except Error as e:
            logger.error(f"Error inserting data to table: {e}")
            self.connection.rollback()
            return False, str(e)
    
    def get_all_tables(self):
        """Get list of all data tables (excluding system tables)"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            query = """
            SELECT TABLE_NAME 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = %s 
            AND TABLE_NAME NOT IN ('custom_columns')
            ORDER BY TABLE_NAME
            """
            self.cursor.execute(query, (Config.MYSQL_DATABASE,))
            
            tables = []
            for row in self.cursor.fetchall():
                table_name = row[0]
                # Get row count
                self.cursor.execute(f"SELECT COUNT(*) FROM `{table_name}`")
                count = self.cursor.fetchone()[0]
                
                tables.append({
                    'name': table_name,
                    'row_count': count
                })
            
            return tables
            
        except Error as e:
            logger.error(f"Error getting tables: {e}")
            return []
    
    def get_data_from_table(self, table_name, search_term="", limit=10, offset=0):
        """Get data from a specific table with search and pagination"""
        try:
            self.cursor.execute(f"USE {Config.MYSQL_DATABASE}")
            
            # Get table columns
            table_columns = self.get_table_columns(table_name)
            if not table_columns:
                return {'data': [], 'columns': [], 'total_count': 0, 'current_count': 0}
            
            column_names = [col['name'] for col in table_columns]
            
            # Base query
            base_query = f"SELECT * FROM `{table_name}`"
            count_query = f"SELECT COUNT(*) FROM `{table_name}`"
            
            # Add search condition if provided
            if search_term:
                # Search in text columns only
                text_columns = [col['name'] for col in table_columns if col['name'] not in ['id', 'upload_timestamp', 'transfer_timestamp']]
                search_conditions = [f"`{col}` LIKE %s" for col in text_columns]
                search_condition = f" WHERE {' OR '.join(search_conditions)}"
                
                base_query += search_condition
                count_query += search_condition
                
                search_param = f"%{search_term}%"
                search_params = [search_param] * len(text_columns)
                
                # Get total count
                self.cursor.execute(count_query, search_params)
                total_count = self.cursor.fetchone()[0]
                
                # Get data with pagination
                data_query = base_query + " ORDER BY id DESC LIMIT %s OFFSET %s"
                self.cursor.execute(data_query, search_params + [limit, offset])
            else:
                # Get total count
                self.cursor.execute(count_query)
                total_count = self.cursor.fetchone()[0]
                
                # Get data with pagination
                data_query = base_query + " ORDER BY id DESC LIMIT %s OFFSET %s"
                self.cursor.execute(data_query, [limit, offset])
            
            # Fetch data
            rows = self.cursor.fetchall()
            
            # Convert to list of dictionaries
            data = []
            for row in rows:
                row_dict = {}
                for i, value in enumerate(row):
                    row_dict[column_names[i]] = value
                data.append(row_dict)
            
            return {
                'data': data,
                'columns': column_names,
                'total_count': total_count,
                'current_count': len(data)
            }
            
        except Error as e:
            logger.error(f"Error getting data from table: {e}")
            return {'data': [], 'columns': [], 'total_count': 0, 'current_count': 0}

    def get_data_with_search(self, search_term='', limit=10, offset=0, table_name='clean_data'):
        """Get data with search functionality and pagination from specified table"""
        try:
            # Validate table name to prevent SQL injection
            if not self.table_exists(table_name):
                return [], [], 0
            
            # Base query for specified table
            base_query = f"SELECT * FROM `{table_name}`"
            count_query = f"SELECT COUNT(*) FROM `{table_name}`"
            params = []
            
            # Add search conditions if search term provided
            if search_term:
                # Get all columns first
                self.cursor.execute(f"DESCRIBE `{table_name}`")
                columns = [row[0] for row in self.cursor.fetchall()]
                
                # Create search conditions for all columns
                search_conditions = []
                for col in columns:
                    if col not in ['id', 'row_hash']:  # Skip system columns
                        search_conditions.append(f"`{col}` LIKE %s")
                        params.append(f"%{search_term}%")
                
                if search_conditions:
                    where_clause = " WHERE " + " OR ".join(search_conditions)
                    base_query += where_clause
                    count_query += where_clause
            
            # Get total count
            self.cursor.execute(count_query, params)
            total_count = self.cursor.fetchone()[0]
            
            # Add pagination
            base_query += " ORDER BY id DESC LIMIT %s OFFSET %s"
            params.extend([limit, offset])
            
            # Execute main query
            self.cursor.execute(base_query, params)
            rows = self.cursor.fetchall()
            
            # Get column names
            self.cursor.execute(f"DESCRIBE `{table_name}`")
            columns = [row[0] for row in self.cursor.fetchall()]
            
            # Convert to list of dictionaries
            data = []
            for row in rows:
                row_dict = {}
                for i, col in enumerate(columns):
                    row_dict[col] = row[i]
                data.append(row_dict)
            
            return data, columns, total_count
            
        except mysql.connector.Error as e:
            print(f"Error getting data with search: {e}")
            return [], [], 0
    
    def table_exists(self, table_name):
        """Check if a table exists in the database"""
        try:
            self.cursor.execute("""
                SELECT COUNT(*) 
                FROM information_schema.tables 
                WHERE table_schema = DATABASE() AND table_name = %s
            """, (table_name,))
            return self.cursor.fetchone()[0] > 0
        except mysql.connector.Error as e:
            print(f"Error checking table existence: {e}")
            return False
    
    def get_all_tables(self):
        """Get list of all data tables with row counts"""
        try:
            # Get all tables that contain data (excluding system tables)
            self.cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = DATABASE()
                AND table_name NOT IN ('custom_columns')
                ORDER BY table_name
            """)
            
            tables = []
            for (table_name,) in self.cursor.fetchall():
                # Get row count for each table
                try:
                    self.cursor.execute(f"SELECT COUNT(*) FROM `{table_name}`")
                    row_count = self.cursor.fetchone()[0]
                    tables.append({
                        'name': table_name,
                        'row_count': row_count
                    })
                except mysql.connector.Error:
                    # Skip tables that can't be queried
                    continue
            
            return tables
            
        except mysql.connector.Error as e:
            print(f"Error getting tables: {e}")
            return []
    
    def close_connection(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
        logger.info("Database connection closed")
