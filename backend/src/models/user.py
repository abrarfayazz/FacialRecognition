from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)

    def __repr__(self):
        return f'<User {self.username}>'

class DetectionHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    classroom_name = db.Column(db.String(100), nullable=False)
    teacher_name = db.Column(db.String(100), nullable=False)
    filename = db.Column(db.String(200), nullable=False)
    file_type = db.Column(db.String(20), nullable=False)  # 'image' or 'video'
    head_count = db.Column(db.Integer, nullable=False)
    confidence_threshold = db.Column(db.Float, nullable=False)
    model_type = db.Column(db.String(20), nullable=False)  # 'yolov8' or 'yolov9'
    notes = db.Column(db.Text)
    annotated_image_path = db.Column(db.String(500))  # Path to saved annotated image

    def __repr__(self):
        return f'<DetectionHistory {self.classroom_name} - {self.head_count} heads>'

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    roll_number = db.Column(db.String(50), nullable=False, unique=True)
    class_name = db.Column(db.String(50), nullable=False)
    photo_path = db.Column(db.String(500), nullable=False)  # Path to student photo
    face_encoding = db.Column(db.Text, nullable=False)  # Serialized face encoding
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    def __repr__(self):
        return f'<Student {self.name} - {self.roll_number}>'

class AttendanceRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    classroom_name = db.Column(db.String(100), nullable=False)
    teacher_name = db.Column(db.String(100), nullable=False)
    filename = db.Column(db.String(200), nullable=False)
    total_faces_detected = db.Column(db.Integer, nullable=False)
    total_students_recognized = db.Column(db.Integer, nullable=False)
    confidence_threshold = db.Column(db.Float, nullable=False)
    notes = db.Column(db.Text)
    annotated_image_path = db.Column(db.String(500))  # Path to saved annotated image
    file_type = db.Column(db.String(20), default='image')  # 'image' or 'video'

    def __repr__(self):
        return f'<AttendanceRecord {self.classroom_name} - {self.total_students_recognized} recognized>'

class AttendanceDetail(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    attendance_record_id = db.Column(db.Integer, db.ForeignKey('attendance_record.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    confidence_score = db.Column(db.Float, nullable=False)
    face_location = db.Column(db.String(200))  # JSON string of face coordinates
    
    # Relationships
    attendance_record = db.relationship('AttendanceRecord', backref=db.backref('attendance_details', lazy=True))
    student = db.relationship('Student', backref=db.backref('attendance_details', lazy=True))

    def __repr__(self):
        return f'<AttendanceDetail Student:{self.student_id} Confidence:{self.confidence_score}>'

