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
    """Handle CSV file upload"""
    if 'file' not in request.files:
        flash('No file selected', 'error')
        return redirect(url_for('index'))
    
    file = request.files['file']
    if file.filename == '':
        flash('No file selected', 'error')
        return redirect(url_for('index'))
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        try:
            # Read CSV file
            df = pd.read_csv(filepath)
            
            # Connect to database and insert data
            db = DatabaseManager()
            if db.connect():
                db.create_database_and_schema()
                rows_inserted = db.insert_csv_data(filename, df)
                db.close_connection()
                
                if rows_inserted > 0:
                    flash(f'Successfully uploaded {filename} with {rows_inserted} records', 'success')
                else:
                    flash('Error inserting data into database', 'error')
            else:
                flash('Database connection failed', 'error')
            
            # Clean up uploaded file
            os.remove(filepath)
            
        except Exception as e:
            logger.error(f"Error processing CSV file: {e}")
            flash(f'Error processing CSV file: {str(e)}', 'error')
            if os.path.exists(filepath):
                os.remove(filepath)
    else:
        flash('Invalid file type. Please upload a CSV file.', 'error')
    
    return redirect(url_for('index'))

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

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
