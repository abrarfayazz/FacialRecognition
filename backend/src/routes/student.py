from flask import Blueprint, request, jsonify, current_app
import os
import json
import pickle
import numpy as np
from werkzeug.utils import secure_filename
from datetime import datetime
# import face_recognition  # Removed - using OpenCV instead
from src.models.user import db, Student

student_bp = Blueprint("student", __name__)

# Configuration
UPLOAD_FOLDER = "uploads/students"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def ensure_upload_folder():
    """Ensure the upload folder exists"""
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)

@student_bp.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "service": "student_registration",
        "timestamp": datetime.utcnow().isoformat()
    })

@student_bp.route("/register", methods=["POST"])
def register_student():
    """Register a new student with face encoding"""
    try:
        # Check if required fields are present
        if "file" not in request.files:
            return jsonify({"error": "No photo file provided"}), 400
        
        if "name" not in request.form or "roll_number" not in request.form or "class_name" not in request.form:
            return jsonify({"error": "Missing required fields: name, roll_number, class_name"}), 400

        file = request.files["file"]
        name = request.form["name"].strip()
        roll_number = request.form["roll_number"].strip()
        class_name = request.form["class_name"].strip()

        if file.filename == "":
            return jsonify({"error": "No file selected"}), 400

        if not allowed_file(file.filename):
            return jsonify({"error": "Invalid file type. Allowed: PNG, JPG, JPEG, GIF"}), 400

        # Check if roll number already exists
        existing_student = Student.query.filter_by(roll_number=roll_number).first()
        if existing_student:
            return jsonify({"error": f"Student with roll number {roll_number} already exists"}), 400

        # Ensure upload folder exists
        ensure_upload_folder()

        # Save the uploaded file
        filename = secure_filename(f"{roll_number}_{name}_{file.filename}")
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(file_path)

        # Load and process the image for face recognition
        try:
            image = face_recognition.load_image_file(file_path)
            face_encodings = face_recognition.face_encodings(image)
            
            if len(face_encodings) == 0:
                # Clean up the saved file if no face found
                os.remove(file_path)
                return jsonify({"error": "No face detected in the uploaded image. Please upload a clear photo with a visible face."}) , 400
            
            if len(face_encodings) > 1:
                # Clean up the saved file if multiple faces found
                os.remove(file_path)
                return jsonify({"error": "Multiple faces detected in the image. Please upload a photo with only one person."}) , 400
            
            # Get the face encoding
            face_encoding = face_encodings[0]
            
            # Serialize the face encoding for database storage
            face_encoding_str = json.dumps(face_encoding.tolist())
            
        except Exception as e:
            # Clean up the saved file if processing fails
            if os.path.exists(file_path):
                os.remove(file_path)
            return jsonify({"error": f"Error processing image: {str(e)}"}), 500

        # Save student to database
        try:
            new_student = Student(
                name=name,
                roll_number=roll_number,
                class_name=class_name,
                photo_path=file_path,
                face_encoding=face_encoding_str
            )
            
            db.session.add(new_student)
            db.session.commit()
            
            return jsonify({
                "success": True,
                "message": f"Student {name} registered successfully",
                "student": {
                    "id": new_student.id,
                    "name": new_student.name,
                    "roll_number": new_student.roll_number,
                    "class_name": new_student.class_name,
                    "created_at": new_student.created_at.isoformat()
                }
            }), 201
            
        except Exception as e:
            # Clean up the saved file if database operation fails
            if os.path.exists(file_path):
                os.remove(file_path)
            db.session.rollback()
            return jsonify({"error": f"Database error: {str(e)}"}), 500

    except Exception as e:
        return jsonify({"error": f"Unexpected error: {str(e)}"}), 500

@student_bp.route("/list", methods=["GET"])
def list_students():
    """Get list of all registered students"""
    try:
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get("per_page", 10, type=int)
        class_filter = request.args.get("class", "")
        search = request.args.get("search", "")

        # Build query
        query = Student.query.filter_by(is_active=True)
        
        if class_filter:
            query = query.filter(Student.class_name.ilike(f"%{class_filter}%"))
        
        if search:
            query = query.filter(
                db.or_(
                    Student.name.ilike(f"%{search}%"),
                    Student.roll_number.ilike(f"%{search}%")
                )
            )

        # Paginate results
        students = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )

        return jsonify({
            "students": [{
                "id": student.id,
                "name": student.name,
                "roll_number": student.roll_number,
                "class_name": student.class_name,
                "created_at": student.created_at.isoformat(),
                "photo_available": os.path.exists(student.photo_path) if student.photo_path else False
            } for student in students.items],
            "pagination": {
                "page": students.page,
                "pages": students.pages,
                "per_page": students.per_page,
                "total": students.total,
                "has_next": students.has_next,
                "has_prev": students.has_prev
            }
        })

    except Exception as e:
        return jsonify({"error": f"Error fetching students: {str(e)}"}), 500

@student_bp.route("/delete/<int:student_id>", methods=["DELETE"])
def delete_student(student_id):
    """Delete a student record"""
    try:
        student = Student.query.get_or_404(student_id)
        
        # Delete the photo file if it exists
        if student.photo_path and os.path.exists(student.photo_path):
            os.remove(student.photo_path)
        
        # Mark as inactive instead of deleting (soft delete)
        student.is_active = False
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": f"Student {student.name} deleted successfully"
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Error deleting student: {str(e)}"}), 500

@student_bp.route("/stats", methods=["GET"])
def get_student_stats():
    """Get statistics about registered students"""
    try:
        total_students = Student.query.filter_by(is_active=True).count()
        
        # Get class distribution
        class_stats = db.session.query(
            Student.class_name,
            db.func.count(Student.id).label("count")
        ).filter_by(is_active=True).group_by(Student.class_name).all()
        
        return jsonify({
            "total_students": total_students,
            "classes": [{"class_name": stat.class_name, "student_count": stat.count} for stat in class_stats]
        })

    except Exception as e:
        return jsonify({"error": f"Error fetching statistics: {str(e)}"}), 500

