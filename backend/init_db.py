import sqlite3
import os
from datetime import datetime

def init_database():
    """Initialize the database with required tables"""
    db_path = 'src/database/app.db'
    
    # Create database directory if it doesn't exist
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username VARCHAR(80) UNIQUE NOT NULL,
            email VARCHAR(120) UNIQUE NOT NULL
        )
    ''')
    
    # Create detection_history table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS detection_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            classroom_name VARCHAR(100) NOT NULL,
            teacher_name VARCHAR(100) NOT NULL,
            filename VARCHAR(200) NOT NULL,
            file_type VARCHAR(20) NOT NULL,
            head_count INTEGER NOT NULL,
            confidence_threshold REAL NOT NULL,
            model_type VARCHAR(20) NOT NULL,
            notes TEXT,
            annotated_image_path VARCHAR(500)
        )
    ''')
    
    # Create students table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(100) NOT NULL,
            roll_number VARCHAR(50) UNIQUE NOT NULL,
            class_name VARCHAR(50) NOT NULL,
            photo_path VARCHAR(500),
            face_encoding BLOB,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1
        )
    ''')
    
    # Create attendance_record table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS attendance_record (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            classroom_name VARCHAR(100) NOT NULL,
            teacher_name VARCHAR(100) NOT NULL,
            filename VARCHAR(200) NOT NULL,
            total_faces_detected INTEGER NOT NULL,
            total_students_recognized INTEGER NOT NULL,
            confidence_threshold REAL NOT NULL,
            notes TEXT,
            annotated_image_path VARCHAR(500)
        )
    ''')
    
    # Create attendance_detail table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS attendance_detail (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            attendance_record_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            confidence_score REAL NOT NULL,
            face_location VARCHAR(200),
            FOREIGN KEY (attendance_record_id) REFERENCES attendance_record (id),
            FOREIGN KEY (student_id) REFERENCES students (id)
        )
    ''')
    
    # Create indexes for better performance
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_students_class ON students(class_name)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_students_roll ON students(roll_number)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_attendance_record_classroom ON attendance_record(classroom_name)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_attendance_record_timestamp ON attendance_record(timestamp)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_attendance_detail_record ON attendance_detail(attendance_record_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_attendance_detail_student ON attendance_detail(student_id)')
    
    conn.commit()
    conn.close()
    
    print("Database initialized successfully!")

if __name__ == '__main__':
    init_database()

