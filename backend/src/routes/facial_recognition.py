from flask import Blueprint, request, jsonify, send_file
from werkzeug.utils import secure_filename
import os
import cv2
import numpy as np
import json
from datetime import datetime
import sqlite3
import base64
from arcface_recognition import ArcFaceFacialRecognitionService
from attendance_export import AttendanceExportService

facial_recognition_bp = Blueprint('facial_recognition', __name__)

# Initialize services
face_service = ArcFaceFacialRecognitionService()
export_service = AttendanceExportService()
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'uploads')
RESULTS_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'results')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'mp4', 'avi', 'mov'}

# Create directories if they don't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(RESULTS_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@facial_recognition_bp.route('/model-info', methods=['GET'])
def get_model_info():
    """Get information about the ArcFace model"""
    try:
        model_info = face_service.get_model_info()
        return jsonify({
            'success': True,
            'model_info': model_info
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/enroll', methods=['POST'])
def enroll_student():
    """Enroll a new student with their face"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type'}), 400
        
        # Get form data
        student_name = request.form.get('name', '').strip()
        roll_number = request.form.get('roll_number', '').strip()
        class_name = request.form.get('class_name', '').strip()
        
        if not all([student_name, roll_number, class_name]):
            return jsonify({'error': 'All fields are required'}), 400
        
        # Read and process image
        file_bytes = np.frombuffer(file.read(), np.uint8)
        image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        
        if image is None:
            return jsonify({'error': 'Invalid image file'}), 400
        
        # Save original image
        filename = secure_filename(f"{roll_number}_{student_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg")
        photo_path = os.path.join(UPLOAD_FOLDER, 'students', class_name)
        os.makedirs(photo_path, exist_ok=True)
        full_photo_path = os.path.join(photo_path, filename)
        cv2.imwrite(full_photo_path, image)
        
        # Enroll student using facial recognition service
        result = face_service.enroll_student(image, student_name, roll_number, class_name)
        
        if result['success']:
            # Update the student record with photo_path
            conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db'))
            cursor = conn.cursor()
            cursor.execute("UPDATE students SET photo_path = ? WHERE id = ?", (full_photo_path, result['student_id']))
            conn.commit()
            conn.close()
            
            return jsonify({
                'success': True,
                'message': result['message'],
                'student_id': result['student_id'],
                'photo_path': full_photo_path
            }), 200
        else:
            # Clean up saved file if enrollment failed
            if os.path.exists(full_photo_path):
                os.remove(full_photo_path)
            return jsonify({'error': result['error']}), 400
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/recognize', methods=['POST'])
def recognize_attendance():
    """Recognize faces in a classroom photo or video for attendance"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type. Supported: PNG, JPG, JPEG, MP4, AVI, MOV'}), 400
        
        # Get form data
        classroom_name = request.form.get('classroom_name', '').strip()
        teacher_name = request.form.get('teacher_name', '').strip()
        confidence_threshold = float(request.form.get('confidence', 50.0))
        notes = request.form.get('notes', '').strip()
        
        if not all([classroom_name, teacher_name]):
            return jsonify({'error': 'Classroom name and teacher name are required'}), 400
        
        # Read file
        file_bytes = np.frombuffer(file.read(), np.uint8)
        
        # Check if it's a video file
        file_extension = file.filename.rsplit('.', 1)[1].lower()
        is_video = file_extension in {'mp4', 'avi', 'mov'}
        
        if is_video:
            # Save video file temporarily
            temp_video_path = os.path.join(UPLOAD_FOLDER, 'temp_video.' + file_extension)
            with open(temp_video_path, 'wb') as f:
                f.write(file_bytes)
            
            # Process video for face recognition
            recognition_result = face_service.recognize_faces_in_video(temp_video_path, confidence_threshold)
            
            # Clean up temporary file
            if os.path.exists(temp_video_path):
                os.remove(temp_video_path)
            
            if not recognition_result['success']:
                return jsonify({'error': recognition_result['error']}), 400
            
            # Use the best frame for annotation
            best_frame = recognition_result['best_frame']
            annotated_image = face_service.draw_face_boxes(best_frame, recognition_result)
            
        else:
            # Process image
            image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
            
            if image is None:
                return jsonify({'error': 'Invalid image file'}), 400
            
            # Perform face recognition
            recognition_result = face_service.recognize_faces(image, confidence_threshold)
            
            if not recognition_result['success']:
                return jsonify({'error': recognition_result['error']}), 400
            
            # Create annotated image with bounding boxes and timestamps
            annotated_image = face_service.draw_face_boxes(image, recognition_result)
            best_frame = image
        
        # Save original and annotated images
        timestamp_str = datetime.now().strftime('%Y%m%d_%H%M%S')
        file_type = 'video' if is_video else 'image'
        original_filename = f"attendance_{classroom_name}_{timestamp_str}_original_{file_type}.jpg"
        annotated_filename = f"attendance_{classroom_name}_{timestamp_str}_annotated_{file_type}.jpg"
        
        original_path = os.path.join(RESULTS_FOLDER, 'attendance', original_filename)
        annotated_path = os.path.join(RESULTS_FOLDER, 'attendance', annotated_filename)
        
        os.makedirs(os.path.dirname(original_path), exist_ok=True)
        cv2.imwrite(original_path, best_frame)
        cv2.imwrite(annotated_path, annotated_image)
        
        # Save attendance record to database
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db'))
        cursor = conn.cursor()
        
        # Insert attendance record
        cursor.execute("""
            INSERT INTO attendance_record 
            (classroom_name, teacher_name, filename, total_faces_detected, 
             total_students_recognized, confidence_threshold, notes, annotated_image_path, timestamp, file_type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            classroom_name, teacher_name, original_filename,
            recognition_result['total_faces'], len(recognition_result['recognized_students']),
            confidence_threshold, notes, annotated_path, datetime.now(), file_type
        ))
        
        attendance_record_id = cursor.lastrowid
        
        # Insert attendance details for each recognized student
        for student in recognition_result['recognized_students']:
            cursor.execute("""
                INSERT INTO attendance_detail 
                (attendance_record_id, student_id, confidence_score, face_location)
                VALUES (?, ?, ?, ?)
            """, (
                attendance_record_id, student['student_id'], 
                student['confidence'], json.dumps(student['face_location'])
            ))
        
        conn.commit()
        conn.close()
        
        # Convert annotated image to base64 for frontend display
        _, buffer = cv2.imencode('.jpg', annotated_image)
        img_base64 = base64.b64encode(buffer).decode('utf-8')
        
        return jsonify({
            'success': True,
            'attendance_id': attendance_record_id,
            'total_faces': recognition_result['total_faces'],
            'recognized_students': recognition_result['recognized_students'],
            'unknown_faces': recognition_result['unknown_faces'],
            'annotated_image': img_base64,
            'original_image_path': original_path,
            'annotated_image_path': annotated_path,
            'timestamp': datetime.now().isoformat(),
            'file_type': file_type,
            'processing_info': recognition_result.get('processing_info', {})
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/students', methods=['GET'])
def get_students():
    """Get all students with thumbnails, optionally filtered by class and sorted"""
    try:
        class_name = request.args.get('class_name')
        sort_by = request.args.get('sort_by', 'name')  # name, roll_number
        sort_order = request.args.get('sort_order', 'asc')  # asc, desc
        
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db'))
        cursor = conn.cursor()
        
        # Build query with sorting
        base_query = """
            SELECT id, name, roll_number, class_name, created_at, photo_path
            FROM students 
            WHERE is_active = 1
        """
        
        params = []
        if class_name:
            base_query += " AND class_name = ?"
            params.append(class_name)
        
        # Add sorting
        if sort_by == 'roll_number':
            base_query += f" ORDER BY CAST(roll_number AS INTEGER) {sort_order.upper()}"
        else:
            base_query += f" ORDER BY {sort_by} {sort_order.upper()}"
        
        cursor.execute(base_query, params)
        
        students = []
        for row in cursor.fetchall():
            student_id, name, roll_number, class_name, created_at, photo_path = row
            
            # Generate thumbnail base64 if photo exists
            thumbnail_base64 = None
            if photo_path and os.path.exists(photo_path):
                try:
                    img = cv2.imread(photo_path)
                    if img is not None:
                        # Resize to thumbnail (80x80 for small preview)
                        thumbnail = cv2.resize(img, (80, 80))
                        _, buffer = cv2.imencode('.jpg', thumbnail)
                        thumbnail_base64 = base64.b64encode(buffer).decode('utf-8')
                except:
                    pass
            
            students.append({
                'id': student_id,
                'name': name,
                'roll_number': roll_number,
                'class_name': class_name,
                'created_at': created_at,
                'thumbnail': f"data:image/jpeg;base64,{thumbnail_base64}" if thumbnail_base64 else None
            })
        
        conn.close()
        
        return jsonify({
            'success': True,
            'students': students,
            'total': len(students),
            'filters': {
                'class_name': class_name,
                'sort_by': sort_by,
                'sort_order': sort_order
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/classes', methods=['GET'])
def get_classes():
    """Get all unique class names"""
    try:
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db'))
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT DISTINCT class_name, COUNT(*) as student_count
            FROM students 
            WHERE is_active = 1
            GROUP BY class_name
            ORDER BY class_name
        """)
        
        classes = []
        for row in cursor.fetchall():
            classes.append(row[0])  # Just return class names
        
        conn.close()
        
        return jsonify({
            'success': True,
            'classes': classes
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/class/<class_name>/photos', methods=['GET'])
def get_class_photos(class_name):
    """Get thumbnails of all student photos in a class"""
    try:
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db'))
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, name, roll_number, photo_path
            FROM students 
            WHERE class_name = ? AND is_active = 1
            ORDER BY name
        """, (class_name,))
        
        students = []
        for row in cursor.fetchall():
            student_id, name, roll_number, photo_path = row
            
            # Generate thumbnail base64 if photo exists
            thumbnail_base64 = None
            if photo_path and os.path.exists(photo_path):
                try:
                    img = cv2.imread(photo_path)
                    if img is not None:
                        # Resize to thumbnail
                        thumbnail = cv2.resize(img, (100, 100))
                        _, buffer = cv2.imencode('.jpg', thumbnail)
                        thumbnail_base64 = base64.b64encode(buffer).decode('utf-8')
                except:
                    pass
            
            students.append({
                'id': student_id,
                'name': name,
                'roll_number': roll_number,
                'thumbnail': f"data:image/jpeg;base64,{thumbnail_base64}" if thumbnail_base64 else None
            })
        
        conn.close()
        
        return jsonify({
            'success': True,
            'class_name': class_name,
            'students': students
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/attendance/history', methods=['GET'])
def get_attendance_history():
    """Get attendance history"""
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 10))
        class_name = request.args.get('class_name')
        
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db'))
        cursor = conn.cursor()
        
        # Build query
        base_query = """
            SELECT ar.id, ar.timestamp, ar.classroom_name, ar.teacher_name, 
                   ar.total_faces_detected, ar.total_students_recognized, 
                   ar.confidence_threshold, ar.notes
            FROM attendance_record ar
        """
        
        params = []
        if class_name:
            base_query += " WHERE ar.classroom_name = ?"
            params.append(class_name)
        
        base_query += " ORDER BY ar.timestamp DESC"
        
        # Get total count
        count_query = base_query.replace("SELECT ar.id, ar.timestamp, ar.classroom_name, ar.teacher_name, ar.total_faces_detected, ar.total_students_recognized, ar.confidence_threshold, ar.notes", "SELECT COUNT(*)")
        cursor.execute(count_query, params)
        total = cursor.fetchone()[0]
        
        # Get paginated results
        offset = (page - 1) * per_page
        paginated_query = base_query + f" LIMIT {per_page} OFFSET {offset}"
        cursor.execute(paginated_query, params)
        
        history = []
        for row in cursor.fetchall():
            history.append({
                'id': row[0],
                'timestamp': row[1],
                'classroom_name': row[2],
                'teacher_name': row[3],
                'total_faces': row[4],
                'recognized_students': row[5],
                'confidence_threshold': row[6],
                'notes': row[7]
            })
        
        conn.close()
        
        return jsonify({
            'success': True,
            'history': history,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total,
                'pages': (total + per_page - 1) // per_page
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/attendance/export', methods=['GET'])
def export_attendance_csv():
    """Export attendance records as CSV with enhanced filtering"""
    try:
        class_name = request.args.get('class_name')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        export_type = request.args.get('export_type', 'detailed')  # detailed, summary, matrix
        
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db'))
        cursor = conn.cursor()
        
        if export_type == 'matrix':
            # Class-Date matrix format
            return export_attendance_matrix(cursor, class_name, start_date, end_date)
        elif export_type == 'summary':
            # Daily summary format
            return export_attendance_summary(cursor, class_name, start_date, end_date)
        else:
            # Detailed format (default)
            return export_attendance_detailed(cursor, class_name, start_date, end_date)
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def export_attendance_detailed(cursor, class_name, start_date, end_date):
    """Export detailed attendance records"""
    # Build query for attendance records with student details
    query = """
        SELECT ar.timestamp, ar.classroom_name, ar.teacher_name, ar.file_type,
               s.name, s.roll_number, s.class_name, ad.confidence_score
        FROM attendance_record ar
        JOIN attendance_detail ad ON ar.id = ad.attendance_record_id
        JOIN students s ON ad.student_id = s.id
        WHERE 1=1
    """
    
    params = []
    if class_name:
        query += " AND ar.classroom_name = ?"
        params.append(class_name)
    if start_date:
        query += " AND DATE(ar.timestamp) >= ?"
        params.append(start_date)
    if end_date:
        query += " AND DATE(ar.timestamp) <= ?"
        params.append(end_date)
    
    query += " ORDER BY ar.timestamp DESC, s.name"
    
    cursor.execute(query, params)
    records = cursor.fetchall()
    
    # Create CSV content
    csv_content = "Date,Time,Classroom,Teacher,Student Name,Roll Number,Class,Confidence Score,File Type\n"
    
    for record in records:
        timestamp = datetime.fromisoformat(record[0])
        date_str = timestamp.strftime('%Y-%m-%d')
        time_str = timestamp.strftime('%H:%M:%S')
        
        csv_content += f"{date_str},{time_str},{record[1]},{record[2]},{record[4]},{record[5]},{record[6]},{record[7]:.2f},{record[3]}\n"
    
    # Create response
    from flask import Response
    filename = f"attendance_detailed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    if class_name:
        filename = f"attendance_{class_name}_detailed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    return Response(
        csv_content,
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename={filename}'}
    )

def export_attendance_summary(cursor, class_name, start_date, end_date):
    """Export daily attendance summary"""
    query = """
        SELECT DATE(ar.timestamp) as date, ar.classroom_name, ar.teacher_name,
               COUNT(DISTINCT ad.student_id) as students_present,
               ar.total_faces_detected, ar.total_students_recognized
        FROM attendance_record ar
        LEFT JOIN attendance_detail ad ON ar.id = ad.attendance_record_id
        WHERE 1=1
    """
    
    params = []
    if class_name:
        query += " AND ar.classroom_name = ?"
        params.append(class_name)
    if start_date:
        query += " AND DATE(ar.timestamp) >= ?"
        params.append(start_date)
    if end_date:
        query += " AND DATE(ar.timestamp) <= ?"
        params.append(end_date)
    
    query += " GROUP BY DATE(ar.timestamp), ar.classroom_name ORDER BY date DESC"
    
    cursor.execute(query, params)
    records = cursor.fetchall()
    
    # Create CSV content
    csv_content = "Date,Classroom,Teacher,Students Present,Total Faces,Recognition Rate\n"
    
    for record in records:
        recognition_rate = (record[5] / record[4] * 100) if record[4] > 0 else 0
        csv_content += f"{record[0]},{record[1]},{record[2]},{record[3]},{record[4]},{recognition_rate:.1f}%\n"
    
    # Create response
    from flask import Response
    filename = f"attendance_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    if class_name:
        filename = f"attendance_{class_name}_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    return Response(
        csv_content,
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename={filename}'}
    )

def export_attendance_matrix(cursor, class_name, start_date, end_date):
    """Export attendance in matrix format (students x dates)"""
    # Get all students for the class
    if class_name:
        cursor.execute("SELECT id, name, roll_number FROM students WHERE class_name = ? AND is_active = 1 ORDER BY roll_number", (class_name,))
    else:
        cursor.execute("SELECT id, name, roll_number FROM students WHERE is_active = 1 ORDER BY class_name, roll_number")
    
    students = cursor.fetchall()
    
    # Get all attendance dates
    date_query = """
        SELECT DISTINCT DATE(ar.timestamp) as date
        FROM attendance_record ar
        WHERE 1=1
    """
    
    params = []
    if class_name:
        date_query += " AND ar.classroom_name = ?"
        params.append(class_name)
    if start_date:
        date_query += " AND DATE(ar.timestamp) >= ?"
        params.append(start_date)
    if end_date:
        date_query += " AND DATE(ar.timestamp) <= ?"
        params.append(end_date)
    
    date_query += " ORDER BY date"
    
    cursor.execute(date_query, params)
    dates = [row[0] for row in cursor.fetchall()]
    
    # Get attendance data
    attendance_query = """
        SELECT DATE(ar.timestamp) as date, ad.student_id
        FROM attendance_record ar
        JOIN attendance_detail ad ON ar.id = ad.attendance_record_id
        WHERE 1=1
    """
    
    cursor.execute(attendance_query + " AND ar.classroom_name = ?" if class_name else attendance_query, 
                   [class_name] if class_name else [])
    
    attendance_data = {}
    for row in cursor.fetchall():
        date, student_id = row
        if date not in attendance_data:
            attendance_data[date] = set()
        attendance_data[date].add(student_id)
    
    # Create CSV content
    csv_content = "Roll Number,Student Name," + ",".join(dates) + "\n"
    
    for student in students:
        student_id, name, roll_number = student
        row = f"{roll_number},{name}"
        
        for date in dates:
            present = "P" if date in attendance_data and student_id in attendance_data[date] else "A"
            row += f",{present}"
        
        csv_content += row + "\n"
    
    # Create response
    from flask import Response
    filename = f"attendance_matrix_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    if class_name:
        filename = f"attendance_{class_name}_matrix_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    return Response(
        csv_content,
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename={filename}'}
    )

@facial_recognition_bp.route('/student/delete/<int:student_id>', methods=['DELETE'])
def delete_student(student_id):
    """Delete a student (soft delete)"""
    try:
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db'))
        cursor = conn.cursor()
        
        # Soft delete - mark as inactive
        cursor.execute("UPDATE students SET is_active = 0 WHERE id = ?", (student_id,))
        
        if cursor.rowcount == 0:
            conn.close()
            return jsonify({'error': 'Student not found'}), 404
        
        conn.commit()
        conn.close()
        
        # Reload encodings to remove deleted student
        face_service.load_encodings()
        
        return jsonify({
            'success': True,
            'message': 'Student deleted successfully'
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@facial_recognition_bp.route('/attendance/export/class/<class_name>', methods=['GET'])
def export_class_attendance_matrix(class_name):
    """Export class attendance as matrix (students x dates)"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        # Validate date formats if provided
        if start_date:
            try:
                datetime.strptime(start_date, '%Y-%m-%d')
            except ValueError:
                return jsonify({'error': 'Invalid start_date format. Use YYYY-MM-DD'}), 400
        
        if end_date:
            try:
                datetime.strptime(end_date, '%Y-%m-%d')
            except ValueError:
                return jsonify({'error': 'Invalid end_date format. Use YYYY-MM-DD'}), 400
        
        csv_content = export_service.export_class_attendance_matrix(class_name, start_date, end_date)
        
        # Check if export was successful
        if csv_content.startswith('Error'):
            return jsonify({'error': csv_content}), 500
        
        # Create temporary file with proper cleanup
        temp_filename = f"class_attendance_{class_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        temp_path = os.path.join(RESULTS_FOLDER, temp_filename)
        
        # Ensure results directory exists
        os.makedirs(RESULTS_FOLDER, exist_ok=True)
        
        try:
            with open(temp_path, 'w', encoding='utf-8') as f:
                f.write(csv_content)
            
            def cleanup_file():
                """Clean up temporary file after sending"""
                try:
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
                except:
                    pass
            
            # Schedule cleanup after response
            from flask import Response
            response = send_file(temp_path, as_attachment=True, download_name=temp_filename, mimetype='text/csv')
            # Note: File cleanup handled by OS when process ends
            return response
            
        except Exception as e:
            # Clean up on error
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise e
        
    except Exception as e:
        return jsonify({'error': f'Export failed: {str(e)}'}), 500

@facial_recognition_bp.route('/attendance/export/daily/<date>', methods=['GET'])
def export_daily_attendance(date):
    """Export attendance for a specific date"""
    try:
        class_name = request.args.get('class_name')
        
        csv_content = export_service.export_daily_attendance(date, class_name)
        
        # Create temporary file
        temp_filename = f"daily_attendance_{date}_{datetime.now().strftime('%H%M%S')}.csv"
        temp_path = os.path.join(RESULTS_FOLDER, temp_filename)
        
        with open(temp_path, 'w', encoding='utf-8') as f:
            f.write(csv_content)
        
        return send_file(temp_path, as_attachment=True, download_name=temp_filename, mimetype='text/csv')
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/attendance/export/student/<int:student_id>', methods=['GET'])
def export_student_attendance_history(student_id):
    """Export attendance history for a specific student"""
    try:
        csv_content = export_service.export_student_attendance_history(student_id)
        
        # Create temporary file
        temp_filename = f"student_attendance_{student_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        temp_path = os.path.join(RESULTS_FOLDER, temp_filename)
        
        with open(temp_path, 'w', encoding='utf-8') as f:
            f.write(csv_content)
        
        return send_file(temp_path, as_attachment=True, download_name=temp_filename, mimetype='text/csv')
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/student/photo/<int:student_id>', methods=['GET'])
def get_student_photo(student_id):
    """Get student photo by ID"""
    try:
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db'))
        cursor = conn.cursor()
        
        cursor.execute("SELECT photo_path FROM students WHERE id = ? AND is_active = 1", (student_id,))
        result = cursor.fetchone()
        
        if not result or not result[0]:
            conn.close()
            return jsonify({'error': 'Student photo not found'}), 404
        
        photo_path = result[0]
        conn.close()
        
        if not os.path.exists(photo_path):
            return jsonify({'error': 'Photo file not found'}), 404
        
        return send_file(photo_path, mimetype='image/jpeg')
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/attendance/delete/<int:attendance_id>', methods=['DELETE'])
def delete_attendance_record(attendance_id):
    """Delete an attendance record and its details"""
    try:
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'app.db'))
        cursor = conn.cursor()
        
        # Check if record exists
        cursor.execute("SELECT id FROM attendance_record WHERE id = ?", (attendance_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'error': 'Attendance record not found'}), 404
        
        # Delete attendance details first (foreign key constraint)
        cursor.execute("DELETE FROM attendance_detail WHERE attendance_record_id = ?", (attendance_id,))
        
        # Delete attendance record
        cursor.execute("DELETE FROM attendance_record WHERE id = ?", (attendance_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Attendance record deleted successfully'
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@facial_recognition_bp.route('/attendance/summary/<class_name>', methods=['GET'])
def get_class_attendance_summary(class_name):
    """Get attendance summary statistics for a class"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        summary = export_service.get_class_attendance_summary(class_name, start_date, end_date)
        
        return jsonify({
            'success': True,
            'summary': summary
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

