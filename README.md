# CSV to Database System

A Python-based web application that allows you to upload CSV files, store them in a MySQL database, and manage duplicate data with an intuitive web interface.

## Features

- **CSV File Upload**: Upload multiple CSV files through a modern web interface
- **Single Table Storage**: All CSV data is initially stored in a single `raw_data` table
- **Duplicate Detection**: Automatically identifies duplicate records based on content hash
- **Data Transfer**: One-click button to remove duplicates and transfer clean data to a separate table
- **Real-time Statistics**: View counts of total records, clean records, files uploaded, and duplicates removed
- **MySQL Integration**: Full compatibility with MySQL Workbench for database management

## Database Schema

### Tables Created:

1. **raw_data**: Stores all uploaded CSV data
   - `id`: Auto-increment primary key
   - `file_name`: Name of the uploaded CSV file
   - `upload_timestamp`: When the data was uploaded
   - `data_json`: JSON representation of the CSV row data
   - `row_hash`: Hash of the row content for duplicate detection

2. **clean_data**: Stores deduplicated data
   - `id`: Auto-increment primary key
   - `original_file`: Original CSV file name
   - `transfer_timestamp`: When the data was transferred
   - `data_json`: JSON representation of the clean row data
   - `row_hash`: Unique hash of the row content

## Prerequisites

- Python 3.7 or higher
- MySQL Server 5.7 or higher
- MySQL Workbench (for database management)

## Installation & Setup

### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 2. MySQL Setup

1. Install MySQL Server if not already installed
2. Start MySQL service
3. Create a MySQL user (or use root)

### 3. Configure Database Connection

Edit the `.env` file with your MySQL credentials:

```env
MYSQL_HOST=localhost
MYSQL_USER=your_mysql_username
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=csv_database
MYSQL_PORT=3306
SECRET_KEY=your-secret-key-change-this
```

### 4. Run the Application

```bash
python app.py
```

The application will be available at: `http://localhost:5000`

## Usage

### 1. Upload CSV Files
- Navigate to the web interface
- Click "Choose CSV file" or drag and drop a CSV file
- Click "Upload CSV File"
- All data will be stored in the `raw_data` table

### 2. Remove Duplicates and Transfer Data
- After uploading one or more CSV files
- Click the "Remove Duplicates & Transfer Data" button
- Unique records will be transferred to the `clean_data` table
- View updated statistics on the dashboard

### 3. Access Data with MySQL Workbench
- Connect to your MySQL server using MySQL Workbench
- Navigate to the `csv_database` database
- Query the `raw_data` and `clean_data` tables as needed

## Example Queries for MySQL Workbench

```sql
-- View all raw data
SELECT * FROM csv_database.raw_data;

-- View all clean data
SELECT * FROM csv_database.clean_data;

-- Count records by file
SELECT file_name, COUNT(*) as record_count 
FROM csv_database.raw_data 
GROUP BY file_name;

-- View duplicate records
SELECT row_hash, COUNT(*) as duplicate_count 
FROM csv_database.raw_data 
GROUP BY row_hash 
HAVING COUNT(*) > 1;

-- Extract JSON data (example)
SELECT 
    file_name,
    JSON_EXTRACT(data_json, '$') as row_data
FROM csv_database.raw_data 
LIMIT 10;
```

## File Structure

```
csv-to-database/
├── app.py                 # Main Flask application
├── database.py           # Database connection and operations
├── config.py             # Configuration settings
├── requirements.txt      # Python dependencies
├── .env                  # Environment variables (configure this)
├── README.md            # This file
├── templates/
│   └── index.html       # Web interface template
└── uploads/             # Temporary file storage (auto-created)
```

## API Endpoints

- `GET /` - Main dashboard page
- `POST /upload` - Upload CSV file
- `POST /transfer_data` - Transfer unique data to clean table
- `GET /get_stats` - Get current database statistics (JSON)

## Troubleshooting

### Database Connection Issues
1. Verify MySQL server is running
2. Check credentials in `.env` file
3. Ensure MySQL user has proper permissions
4. Test connection using MySQL Workbench first

### CSV Upload Issues
1. Ensure file is in CSV format
2. Check file size (max 16MB)
3. Verify CSV has proper structure
4. Check application logs for detailed errors

### Permission Issues
1. Ensure MySQL user has CREATE, INSERT, SELECT, DELETE permissions
2. Check if the database `csv_database` can be created
3. Verify file system permissions for uploads folder

## Security Notes

- Change the `SECRET_KEY` in `.env` file
- Use strong MySQL passwords
- Consider using environment-specific configurations for production
- The application runs in debug mode by default - disable for production

## Contributing

Feel free to submit issues and enhancement requests!

## License

This project is open source and available under the MIT License.
