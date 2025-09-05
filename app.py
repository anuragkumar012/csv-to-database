from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import pandas as pd
import os
from werkzeug.utils import secure_filename
from database import DatabaseManager
from config import Config
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)

# Ensure MAX_CONTENT_LENGTH is properly set as integer
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() == 'csv'

@app.route('/')
def index():
    """Main page with upload form and statistics"""
    db = DatabaseManager()
    stats = {'raw_records': 0, 'clean_records': 0, 'files_uploaded': 0, 'duplicates_removed': 0}
    
    if db.connect():
        db.create_database_and_schema()
        stats = db.get_table_stats()
        db.close_connection()
    
    return render_template('index.html', stats=stats)

@app.route('/upload', methods=['POST'])
def upload_file():
    """Handle CSV file upload with dynamic table creation"""
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file selected'})
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected'})
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        try:
            # Read CSV file
            df = pd.read_csv(filepath)
            
            # Connect to database
            db = DatabaseManager()
            if db.connect():
                db.create_database_and_schema()
                
                # Check if columns match existing clean_data table
                column_match = db.check_column_match(df.columns.tolist(), 'clean_data')
                
                if column_match.get('match', False):
                    # Columns match, insert into existing table
                    rows_inserted = db.insert_csv_data(filename, df)
                    db.close_connection()
                    
                    if rows_inserted > 0:
                        return jsonify({
                            'success': True, 
                            'message': f'Successfully uploaded {filename} with {rows_inserted} records to existing table',
                            'action': 'inserted_existing',
                            'table': 'clean_data',
                            'rows': rows_inserted
                        })
                    else:
                        return jsonify({'success': False, 'message': 'Error inserting data into database'})
                else:
                    # Columns don't match, create new table
                    table_name = f"data_{filename.replace('.csv', '').replace('-', '_').replace(' ', '_')}"
                    
                    # Create new table
                    success, message = db.create_dynamic_table(table_name, df)
                    
                    if success:
                        # Insert data into new table
                        insert_success, insert_message = db.insert_data_to_table(table_name, filename, df)
                        db.close_connection()
                        
                        if insert_success:
                            return jsonify({
                                'success': True,
                                'message': f'Created new table "{table_name}" and inserted {df.shape[0]} records',
                                'action': 'created_new',
                                'table': table_name,
                                'rows': df.shape[0],
                                'columns_mismatch': {
                                    'missing': column_match.get('missing_in_table', []),
                                    'extra': column_match.get('extra_in_table', [])
                                }
                            })
                        else:
                            return jsonify({'success': False, 'message': f'Table created but failed to insert data: {insert_message}'})
                    else:
                        db.close_connection()
                        return jsonify({'success': False, 'message': f'Failed to create table: {message}'})
            else:
                return jsonify({'success': False, 'message': 'Database connection failed'})
            
            # Clean up uploaded file
            os.remove(filepath)
            
        except Exception as e:
            logger.error(f"Error processing CSV file: {e}")
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'success': False, 'message': f'Error processing CSV file: {str(e)}'})
    else:
        return jsonify({'success': False, 'message': 'Invalid file type. Please upload a CSV file.'})

@app.route('/transfer_data', methods=['POST'])
def transfer_data():
    """Transfer unique data from raw_data to clean_data table"""
    db = DatabaseManager()
    
    if db.connect():
        transferred_rows = db.transfer_unique_data()
        db.close_connection()
        
        if transferred_rows > 0:
            return jsonify({
                'success': True, 
                'message': f'Successfully transferred {transferred_rows} unique records to clean data table',
                'transferred_rows': transferred_rows
            })
        else:
            return jsonify({
                'success': False, 
                'message': 'No data to transfer or transfer failed'
            })
    else:
        return jsonify({
            'success': False, 
            'message': 'Database connection failed'
        })

@app.route('/get_stats')
def get_stats():
    """Get current database statistics"""
    db = DatabaseManager()
    stats = {'raw_records': 0, 'clean_records': 0, 'files_uploaded': 0, 'duplicates_removed': 0}
    
    if db.connect():
        stats = db.get_table_stats()
        duplicate_count = db.get_duplicate_count()
        stats['potential_duplicates'] = duplicate_count
        db.close_connection()
    
    return jsonify(stats)

@app.route('/get_data')
def get_data():
    try:
        search = request.args.get('search', '')
        limit = int(request.args.get('limit', 10))
        offset = int(request.args.get('offset', 0))
        table = request.args.get('table', 'clean_data')
        
        db = DatabaseManager()
        if db.connect():
            db.create_database_and_schema()
            data, columns, total_count = db.get_data_with_search(search, limit, offset, table)
            db.close_connection()
            
            return jsonify({
                'success': True,
                'data': data,
                'columns': columns,
                'current_count': len(data),
                'total_count': total_count
            })
        else:
            return jsonify({'success': False, 'message': 'Database connection failed'}), 500
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/get_tables')
def get_tables():
    try:
        db = DatabaseManager()
        if db.connect():
            db.create_database_and_schema()
            tables = db.get_all_tables()
            db.close_connection()
            
            return jsonify({
                'success': True,
                'tables': tables
            })
        else:
            return jsonify({'success': False, 'message': 'Database connection failed'}), 500
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/add_column', methods=['POST'])
def add_column():
    """Add a new custom column"""
    data = request.get_json()
    column_name = data.get('column_name', '').strip()
    column_type = data.get('column_type', '').strip()
    
    if not column_name or not column_type:
        return jsonify({'success': False, 'message': 'Column name and type are required'})
    
    # Validate column name (alphanumeric and underscores only)
    import re
    if not re.match(r'^[a-zA-Z][a-zA-Z0-9_]*$', column_name):
        return jsonify({'success': False, 'message': 'Column name must start with a letter and contain only letters, numbers, and underscores'})
    
    db = DatabaseManager()
    if db.connect():
        db.create_database_and_schema()
        success, message = db.add_custom_column(column_name, column_type)
        db.close_connection()
        return jsonify({'success': success, 'message': message})
    else:
        return jsonify({'success': False, 'message': 'Database connection failed'})

@app.route('/delete_column', methods=['POST'])
def delete_column():
    """Delete a custom column"""
    data = request.get_json()
    column_name = data.get('column_name', '').strip()
    
    if not column_name:
        return jsonify({'success': False, 'message': 'Column name is required'})
    
    db = DatabaseManager()
    if db.connect():
        db.create_database_and_schema()
        success, message = db.delete_custom_column(column_name)
        db.close_connection()
        return jsonify({'success': success, 'message': message})
    else:
        return jsonify({'success': False, 'message': 'Database connection failed'})

@app.route('/get_custom_columns')
def get_custom_columns():
    """Get list of custom columns"""
    db = DatabaseManager()
    columns = []
    
    if db.connect():
        db.create_database_and_schema()
        columns = db.get_custom_columns()
        db.close_connection()
    
    return jsonify({'columns': columns})

@app.route('/update_cell', methods=['POST'])
def update_cell():
    """Update a single cell in the data table"""
    data = request.get_json()
    row_id = data.get('row_id')
    column_name = data.get('column_name', '').strip()
    new_value = data.get('new_value')
    
    if not row_id or not column_name:
        return jsonify({'success': False, 'message': 'Row ID and column name are required'})
    
    db = DatabaseManager()
    if db.connect():
        db.create_database_and_schema()
        success, message = db.update_cell_data(row_id, column_name, new_value)
        db.close_connection()
        return jsonify({'success': success, 'message': message})
    else:
        return jsonify({'success': False, 'message': 'Database connection failed'})

@app.route('/update_cell_raw', methods=['POST'])
def update_cell_raw():
    """Update a single cell in both clean_data and raw_data tables"""
    data = request.get_json()
    row_id = data.get('row_id')
    column_name = data.get('column_name', '').strip()
    new_value = data.get('new_value')
    
    if not row_id or not column_name:
        return jsonify({'success': False, 'message': 'Row ID and column name are required'})
    
    db = DatabaseManager()
    if db.connect():
        db.create_database_and_schema()
        
        # Update clean_data first
        success1, message1 = db.update_cell_data(row_id, column_name, new_value)
        
        if success1:
            # Update raw_data as well
            success2, message2 = db.update_cell_in_raw_data(row_id, column_name, new_value)
            db.close_connection()
            
            if success2:
                return jsonify({'success': True, 'message': f'Updated clean_data and {message2}'})
            else:
                return jsonify({'success': True, 'message': f'Updated clean_data only. Raw_data update failed: {message2}'})
        else:
            db.close_connection()
            return jsonify({'success': False, 'message': message1})
    else:
        return jsonify({'success': False, 'message': 'Database connection failed'})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
