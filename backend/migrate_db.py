#!/usr/bin/env python3
"""
Database migration script to add file_type column to attendance_record table
"""
import sqlite3
import os
import sys

def migrate_database():
    """Add file_type column to attendance_record table if it doesn't exist"""
    
    # Get the database path
    db_path = os.path.join(os.path.dirname(__file__), 'src', 'database', 'app.db')
    
    if not os.path.exists(db_path):
        print(f"Database not found at {db_path}")
        print("Creating new database...")
        # If database doesn't exist, create it using the Flask app
        return create_new_database()
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if file_type column exists
        cursor.execute("PRAGMA table_info(attendance_record)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'file_type' not in columns:
            print("Adding file_type column to attendance_record table...")
            cursor.execute("ALTER TABLE attendance_record ADD COLUMN file_type TEXT DEFAULT 'image'")
            conn.commit()
            print("✓ file_type column added successfully")
        else:
            print("✓ file_type column already exists")
        
        # Update existing records to have 'image' as default file_type
        cursor.execute("UPDATE attendance_record SET file_type = 'image' WHERE file_type IS NULL")
        conn.commit()
        
        conn.close()
        print("✓ Database migration completed successfully")
        return True
        
    except Exception as e:
        print(f"Error during migration: {e}")
        return False

def create_new_database():
    """Create a new database with all tables"""
    try:
        # Import Flask app and create all tables
        sys.path.insert(0, os.path.dirname(__file__))
        from src.main import app, db
        
        with app.app_context():
            db.create_all()
            print("✓ New database created with all tables")
        
        return True
    except Exception as e:
        print(f"Error creating new database: {e}")
        return False

if __name__ == "__main__":
    print("Starting database migration...")
    success = migrate_database()
    
    if success:
        print("\n🎉 Migration completed successfully!")
        print("You can now run your application.")
    else:
        print("\n❌ Migration failed!")
        print("Please check the error messages above.")
        sys.exit(1)
