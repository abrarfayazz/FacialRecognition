import sqlite3
import csv
import io
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import pandas as pd

class AttendanceExportService:
    def __init__(self, db_path: str = 'src/database/app.db'):
        self.db_path = db_path
        self._ensure_database_exists()
    
    def _ensure_database_exists(self):
        """Ensure database file exists before operations"""
        try:
            if not os.path.exists(self.db_path):
                # Try alternative path
                alt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db')
                if os.path.exists(alt_path):
                    self.db_path = alt_path
                else:
                    raise FileNotFoundError(f"Database file not found at {self.db_path} or {alt_path}")
        except Exception as e:
            raise Exception(f"Database initialization error: {str(e)}")
    
    def export_class_attendance_matrix(self, class_name: str, start_date: str = None, end_date: str = None) -> str:
        """
        Export attendance for a class as a matrix with students as rows and dates as columns
        Returns CSV content as string
        """
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Get all students in the class
            students_query = """
                SELECT id, name, roll_number 
                FROM students 
                WHERE class_name = ? AND is_active = 1
                ORDER BY roll_number
            """
            students_df = pd.read_sql_query(students_query, conn, params=(class_name,))
            
            # Build date filter
            date_filter = ""
            params = [class_name]
            
            if start_date:
                date_filter += " AND DATE(ar.timestamp) >= ?"
                params.append(start_date)
            if end_date:
                date_filter += " AND DATE(ar.timestamp) <= ?"
                params.append(end_date)
            
            # Get attendance records for the class
            attendance_query = f"""
                SELECT DATE(ar.timestamp) as attendance_date,
                       s.id as student_id,
                       s.name,
                       s.roll_number,
                       ad.confidence_score
                FROM attendance_record ar
                JOIN attendance_detail ad ON ar.id = ad.attendance_record_id
                JOIN students s ON ad.student_id = s.id
                WHERE s.class_name = ?{date_filter}
                ORDER BY attendance_date, s.roll_number
            """
            
            attendance_df = pd.read_sql_query(attendance_query, conn, params=params)
            conn.close()
            
            if attendance_df.empty:
                # Create empty matrix with just student info
                csv_content = f"Class: {class_name}\nGenerated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                csv_content += "Roll Number,Student Name\n"
                for _, student in students_df.iterrows():
                    csv_content += f"{student['roll_number']},{student['name']}\n"
                return csv_content
            
            # Get unique dates
            unique_dates = sorted(attendance_df['attendance_date'].unique())
            
            # Create attendance matrix
            attendance_matrix = {}
            for _, student in students_df.iterrows():
                student_id = student['id']
                attendance_matrix[student_id] = {
                    'roll_number': student['roll_number'],
                    'name': student['name'],
                    'attendance': {}
                }
                
                # Initialize all dates as absent
                for date in unique_dates:
                    attendance_matrix[student_id]['attendance'][date] = 'Absent'
            
            # Fill in attendance data
            for _, record in attendance_df.iterrows():
                student_id = record['student_id']
                date = record['attendance_date']
                confidence = record['confidence_score']
                
                if student_id in attendance_matrix:
                    attendance_matrix[student_id]['attendance'][date] = f'Present ({confidence:.1f})'
            
            # Generate CSV content
            csv_content = f"Class: {class_name}\n"
            csv_content += f"Period: {start_date or 'All time'} to {end_date or 'Present'}\n"
            csv_content += f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            
            # Header row
            header = "Roll Number,Student Name," + ",".join(unique_dates) + ",Total Present,Attendance %\n"
            csv_content += header
            
            # Data rows
            for student_id, data in attendance_matrix.items():
                row = f"{data['roll_number']},{data['name']}"
                
                present_count = 0
                for date in unique_dates:
                    status = data['attendance'][date]
                    row += f",{status}"
                    if status.startswith('Present'):
                        present_count += 1
                
                total_days = len(unique_dates)
                attendance_percentage = (present_count / total_days * 100) if total_days > 0 else 0
                
                row += f",{present_count},{attendance_percentage:.1f}%\n"
                csv_content += row
            
            # Summary row
            csv_content += f"\nSummary:\n"
            csv_content += f"Total Students: {len(students_df)}\n"
            csv_content += f"Total Days: {len(unique_dates)}\n"
            csv_content += f"Date Range: {unique_dates[0] if unique_dates else 'N/A'} to {unique_dates[-1] if unique_dates else 'N/A'}\n"
            
            return csv_content
            
        except Exception as e:
            return f"Error generating attendance report: {str(e)}"
    
    def export_daily_attendance(self, date: str, class_name: str = None) -> str:
        """
        Export attendance for a specific date
        """
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Build query
            query = """
                SELECT ar.timestamp, ar.classroom_name, ar.teacher_name,
                       s.name, s.roll_number, s.class_name, 
                       ad.confidence_score, ar.total_faces_detected,
                       ar.total_students_recognized
                FROM attendance_record ar
                JOIN attendance_detail ad ON ar.id = ad.attendance_record_id
                JOIN students s ON ad.student_id = s.id
                WHERE DATE(ar.timestamp) = ?
            """
            
            params = [date]
            if class_name:
                query += " AND s.class_name = ?"
                params.append(class_name)
            
            query += " ORDER BY ar.timestamp, s.class_name, s.roll_number"
            
            df = pd.read_sql_query(query, conn, params=params)
            conn.close()
            
            if df.empty:
                return f"No attendance records found for {date}"
            
            # Generate CSV content
            csv_content = f"Daily Attendance Report\n"
            csv_content += f"Date: {date}\n"
            if class_name:
                csv_content += f"Class: {class_name}\n"
            csv_content += f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            
            csv_content += "Time,Classroom,Teacher,Class,Roll Number,Student Name,Confidence,Total Faces,Total Recognized\n"
            
            for _, record in df.iterrows():
                time_str = datetime.fromisoformat(record['timestamp']).strftime('%H:%M:%S')
                csv_content += f"{time_str},{record['classroom_name']},{record['teacher_name']},"
                csv_content += f"{record['class_name']},{record['roll_number']},{record['name']},"
                csv_content += f"{record['confidence_score']:.2f},{record['total_faces_detected']},{record['total_students_recognized']}\n"
            
            return csv_content
            
        except Exception as e:
            return f"Error generating daily attendance report: {str(e)}"
    
    def export_student_attendance_history(self, student_id: int) -> str:
        """
        Export attendance history for a specific student
        """
        try:
            conn = sqlite3.connect(self.db_path)
            
            query = """
                SELECT ar.timestamp, ar.classroom_name, ar.teacher_name,
                       s.name, s.roll_number, s.class_name,
                       ad.confidence_score, ar.notes
                FROM attendance_record ar
                JOIN attendance_detail ad ON ar.id = ad.attendance_record_id
                JOIN students s ON ad.student_id = s.id
                WHERE s.id = ?
                ORDER BY ar.timestamp DESC
            """
            
            df = pd.read_sql_query(query, conn, params=(student_id,))
            conn.close()
            
            if df.empty:
                return f"No attendance records found for student ID {student_id}"
            
            student_info = df.iloc[0]
            
            # Generate CSV content
            csv_content = f"Student Attendance History\n"
            csv_content += f"Student: {student_info['name']} ({student_info['roll_number']})\n"
            csv_content += f"Class: {student_info['class_name']}\n"
            csv_content += f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            
            csv_content += "Date,Time,Classroom,Teacher,Confidence Score,Notes\n"
            
            for _, record in df.iterrows():
                timestamp = datetime.fromisoformat(record['timestamp'])
                date_str = timestamp.strftime('%Y-%m-%d')
                time_str = timestamp.strftime('%H:%M:%S')
                notes = record['notes'] or ''
                
                csv_content += f"{date_str},{time_str},{record['classroom_name']},"
                csv_content += f"{record['teacher_name']},{record['confidence_score']:.2f},\"{notes}\"\n"
            
            csv_content += f"\nTotal Attendance Records: {len(df)}\n"
            
            return csv_content
            
        except Exception as e:
            return f"Error generating student attendance history: {str(e)}"
    
    def get_class_attendance_summary(self, class_name: str, start_date: str = None, end_date: str = None) -> Dict:
        """
        Get attendance summary statistics for a class
        """
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Get total students in class
            students_query = "SELECT COUNT(*) as total FROM students WHERE class_name = ? AND is_active = 1"
            total_students = pd.read_sql_query(students_query, conn, params=(class_name,)).iloc[0]['total']
            
            # Build date filter
            date_filter = ""
            params = [class_name]
            
            if start_date:
                date_filter += " AND DATE(ar.timestamp) >= ?"
                params.append(start_date)
            if end_date:
                date_filter += " AND DATE(ar.timestamp) <= ?"
                params.append(end_date)
            
            # Get attendance statistics
            stats_query = f"""
                SELECT COUNT(DISTINCT DATE(ar.timestamp)) as total_days,
                       COUNT(DISTINCT ad.student_id) as students_with_attendance,
                       COUNT(*) as total_attendance_records,
                       AVG(ad.confidence_score) as avg_confidence
                FROM attendance_record ar
                JOIN attendance_detail ad ON ar.id = ad.attendance_record_id
                JOIN students s ON ad.student_id = s.id
                WHERE s.class_name = ?{date_filter}
            """
            
            stats = pd.read_sql_query(stats_query, conn, params=params).iloc[0]
            
            # Get daily attendance rates
            daily_query = f"""
                SELECT DATE(ar.timestamp) as date,
                       COUNT(DISTINCT ad.student_id) as present_count
                FROM attendance_record ar
                JOIN attendance_detail ad ON ar.id = ad.attendance_record_id
                JOIN students s ON ad.student_id = s.id
                WHERE s.class_name = ?{date_filter}
                GROUP BY DATE(ar.timestamp)
                ORDER BY date
            """
            
            daily_stats = pd.read_sql_query(daily_query, conn, params=params)
            conn.close()
            
            # Calculate average attendance rate
            if not daily_stats.empty and total_students > 0:
                daily_stats['attendance_rate'] = daily_stats['present_count'] / total_students * 100
                avg_attendance_rate = daily_stats['attendance_rate'].mean()
            else:
                avg_attendance_rate = 0
            
            return {
                'class_name': class_name,
                'total_students': int(total_students),
                'total_days': int(stats['total_days']) if stats['total_days'] else 0,
                'students_with_attendance': int(stats['students_with_attendance']) if stats['students_with_attendance'] else 0,
                'total_attendance_records': int(stats['total_attendance_records']) if stats['total_attendance_records'] else 0,
                'average_confidence': float(stats['avg_confidence']) if stats['avg_confidence'] else 0,
                'average_attendance_rate': float(avg_attendance_rate),
                'daily_attendance': daily_stats.to_dict('records') if not daily_stats.empty else []
            }
            
        except Exception as e:
            return {'error': str(e)}

