from flask import Blueprint, request, jsonify, current_app
import os
import json
import numpy as np
import cv2
from werkzeug.utils import secure_filename
from datetime import datetime
# import face_recognition  # Removed - using OpenCV instead
from src.models.user import db, Student, AttendanceRecord, AttendanceDetail

attendance_bp = Blueprint('attendance', __name__)

# Configuration
UPLOAD_FOLDER = 'uploads/attendance'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'mp4', 'avi', 'mov'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def ensure_upload_folder():
    """Ensure the upload folder exists"""
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)

def get_all_student_encodings():
    """Get all active student face encodings from database"""
    try:
        students = Student.query.filter_by(is_active=True).all()
        known_encodings = []
        known_students = []
        
        for student in students:
            try:
                # Deserialize face encoding
                encoding = np.array(json.loads(student.face_encoding))
                known_encodings.append(encoding)
                known_students.append(student)
            except Exception as e:
                print(f"Error loading encoding for student {student.name}: {e}")
                continue
        
        return known_encodings, known_students
    except Exception as e:
        print(f"Error fetching student encodings: {e}")
        return [], []

def draw_attendance_annotations(image, face_locations, recognized_students, unknown_faces):
    """Draw bounding boxes and labels on the image for attendance"""
    # Convert RGB to BGR for OpenCV
    image_bgr = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
    
    # Draw recognized students
    for i, (top, right, bottom, left) in enumerate(face_locations[:len(recognized_students)]):
        student = recognized_students[i]
        if student:
            # Green box for recognized students
            cv2.rectangle(image_bgr, (left, top), (right, bottom), (0, 255, 0), 2)
            
            # Label with student info
            label = f"{student['name']} ({student['roll_number']})"
            confidence = f"{student['confidence']:.2f}"
            
            # Background for text
            cv2.rectangle(image_bgr, (left, top - 35), (right, top), (0, 255, 0), cv2.FILLED)
            cv2.putText(image_bgr, label, (left + 6, top - 20), cv2.FONT_HERSHEY_DUPLEX, 0.5, (255, 255, 255), 1)
            cv2.putText(image_bgr, confidence, (left + 6, top - 6), cv2.FONT_HERSHEY_DUPLEX, 0.4, (255, 255, 255), 1)
    
    # Draw unknown faces
    for i, (top, right, bottom, left) in enumerate(unknown_faces):
        # Red box for unknown faces
        cv2.rectangle(image_bgr, (left, top), (right, bottom), (0, 0, 255), 2)
        
        # Label for unknown
        cv2.rectangle(image_bgr, (left, top - 25), (right, top), (0, 0, 255), cv2.FILLED)
        cv2.putText(image_bgr, "Unknown", (left + 6, top - 6), cv2.FONT_HERSHEY_DUPLEX, 0.5, (255, 255, 255), 1)
    
    # Convert back to RGB
    return cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)

@attendance_bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'attendance_tracking',
        'timestamp': datetime.utcnow().isoformat()
    })

@attendance_bp.route('/recognize', methods=['POST'])
def recognize_attendance():
    """Recognize students in uploaded image for attendance"""
    try:
        # Check if required fields are present
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        if 'classroom_name' not in request.form or 'teacher_name' not in request.form:
            return jsonify({'error': 'Missing required fields: classroom_name, teacher_name'}), 400

        file = request.files['file']
        classroom_name = request.form['classroom_name'].strip()
        teacher_name = request.form['teacher_name'].strip()
        notes = request.form.get('notes', '').strip()
        confidence_threshold = float(request.form.get('confidence', 0.6))
        annotated = request.form.get('annotated', 'false').lower() == 'true'

        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400

        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type'}), 400

        # Ensure upload folder exists
        ensure_upload_folder()

        # Save the uploaded file temporarily
        filename = secure_filename(f"attendance_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(file_path)

        try:
            # Determine file type
            file_extension = filename.rsplit('.', 1)[1].lower()
            is_video = file_extension in ['mp4', 'avi', 'mov']

            if is_video:
                # For video files, extract first frame
                cap = cv2.VideoCapture(file_path)
                ret, frame = cap.read()
                cap.release()
                
                if not ret:
                    os.remove(file_path)
                    return jsonify({'error': 'Could not read video file'}), 400
                
                # Convert BGR to RGB
                image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            else:
                # Load image file
                image = face_recognition.load_image_file(file_path)

            # Get all registered student encodings
            known_encodings, known_students = get_all_student_encodings()
            
            if not known_encodings:
                os.remove(file_path)
                return jsonify({'error': 'No registered students found. Please register students first.'}), 400

            # Find faces in the uploaded image
            face_locations = face_recognition.face_locations(image)
            face_encodings = face_recognition.face_encodings(image, face_locations)

            if not face_locations:
                os.remove(file_path)
                return jsonify({'error': 'No faces detected in the image'}), 400

            # Recognize faces
            recognized_students = []
            unknown_faces = []
            attendance_details = []

            for i, face_encoding in enumerate(face_encodings):
                # Compare with known faces
                matches = face_recognition.compare_faces(known_encodings, face_encoding, tolerance=confidence_threshold)
                face_distances = face_recognition.face_distance(known_encodings, face_encoding)

                best_match_index = None
                if True in matches:
                    best_match_index = np.argmin(face_distances)
                    
                    if matches[best_match_index]:
                        # Student recognized
                        student = known_students[best_match_index]
                        confidence_score = 1 - face_distances[best_match_index]
                        
                        student_info = {
                            'id': student.id,
                            'name': student.name,
                            'roll_number': student.roll_number,
                            'class_name': student.class_name,
                            'confidence': confidence_score,
                            'face_location': face_locations[i]
                        }
                        
                        recognized_students.append(student_info)
                        
                        # Prepare attendance detail for database
                        attendance_details.append({
                            'student_id': student.id,
                            'confidence_score': confidence_score,
                            'face_location': json.dumps(face_locations[i])
                        })
                    else:
                        unknown_faces.append(face_locations[i])
                else:
                    unknown_faces.append(face_locations[i])

            # Create annotated image if requested
            annotated_image_path = None
            if annotated:
                annotated_image = draw_attendance_annotations(
                    image, 
                    [student['face_location'] for student in recognized_students],
                    recognized_students,
                    unknown_faces
                )
                
                # Save annotated image
                annotated_filename = f"annotated_{filename}"
                annotated_image_path = os.path.join(UPLOAD_FOLDER, annotated_filename)
                
                # Convert RGB to BGR for saving
                annotated_image_bgr = cv2.cvtColor(annotated_image, cv2.COLOR_RGB2BGR)
                cv2.imwrite(annotated_image_path, annotated_image_bgr)

            # Save attendance record to database
            try:
                attendance_record = AttendanceRecord(
                    classroom_name=classroom_name,
                    teacher_name=teacher_name,
                    filename=filename,
                    total_faces_detected=len(face_locations),
                    total_students_recognized=len(recognized_students),
                    confidence_threshold=confidence_threshold,
                    notes=notes,
                    annotated_image_path=annotated_image_path
                )
                
                db.session.add(attendance_record)
                db.session.flush()  # Get the ID
                
                # Save attendance details
                for detail in attendance_details:
                    attendance_detail = AttendanceDetail(
                        attendance_record_id=attendance_record.id,
                        student_id=detail['student_id'],
                        confidence_score=detail['confidence_score'],
                        face_location=detail['face_location']
                    )
                    db.session.add(attendance_detail)
                
                db.session.commit()
                
            except Exception as e:
                db.session.rollback()
                # Clean up files if database operation fails
                if os.path.exists(file_path):
                    os.remove(file_path)
                if annotated_image_path and os.path.exists(annotated_image_path):
                    os.remove(annotated_image_path)
                return jsonify({'error': f'Database error: {str(e)}'}), 500

            # Prepare response
            response_data = {
                'success': True,
                'attendance_record_id': attendance_record.id,
                'total_faces_detected': len(face_locations),
                'total_students_recognized': len(recognized_students),
                'unknown_faces_count': len(unknown_faces),
                'recognized_students': [{
                    'name': student['name'],
                    'roll_number': student['roll_number'],
                    'class_name': student['class_name'],
                    'confidence': round(student['confidence'], 3)
                } for student in recognized_students],
                'classroom_name': classroom_name,
                'teacher_name': teacher_name,
                'timestamp': attendance_record.timestamp.isoformat(),
                'confidence_threshold': confidence_threshold
            }

            # Add annotated image data if requested
            if annotated and annotated_image_path:
                import base64
                with open(annotated_image_path, 'rb') as img_file:
                    img_data = base64.b64encode(img_file.read()).decode('utf-8')
                    response_data['annotated_image'] = f"data:image/jpeg;base64,{img_data}"

            # Clean up original uploaded file
            os.remove(file_path)

            return jsonify(response_data)

        except Exception as e:
            # Clean up files if processing fails
            if os.path.exists(file_path):
                os.remove(file_path)
            return jsonify({'error': f'Error processing file: {str(e)}'}), 500

    except Exception as e:
        return jsonify({'error': f'Unexpected error: {str(e)}'}), 500

@attendance_bp.route('/history', methods=['GET'])
def get_attendance_history():
    """Get attendance history with pagination and filtering"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        classroom_filter = request.args.get('classroom', '')
        teacher_filter = request.args.get('teacher', '')

        # Build query
        query = AttendanceRecord.query
        
        if classroom_filter:
            query = query.filter(AttendanceRecord.classroom_name.ilike(f'%{classroom_filter}%'))
        
        if teacher_filter:
            query = query.filter(AttendanceRecord.teacher_name.ilike(f'%{teacher_filter}%'))

        # Order by timestamp descending
        query = query.order_by(AttendanceRecord.timestamp.desc())

        # Paginate results
        records = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )

        return jsonify({
            'records': [{
                'id': record.id,
                'timestamp': record.timestamp.isoformat(),
                'classroom_name': record.classroom_name,
                'teacher_name': record.teacher_name,
                'filename': record.filename,
                'total_faces_detected': record.total_faces_detected,
                'total_students_recognized': record.total_students_recognized,
                'confidence_threshold': record.confidence_threshold,
                'notes': record.notes
            } for record in records.items],
            'pagination': {
                'page': records.page,
                'pages': records.pages,
                'per_page': records.per_page,
                'total': records.total,
                'has_next': records.has_next,
                'has_prev': records.has_prev
            }
        })

    except Exception as e:
        return jsonify({'error': f'Error fetching attendance history: {str(e)}'}), 500

@attendance_bp.route('/stats', methods=['GET'])
def get_attendance_stats():
    """Get attendance statistics"""
    try:
        total_sessions = AttendanceRecord.query.count()
        total_recognitions = db.session.query(db.func.sum(AttendanceRecord.total_students_recognized)).scalar() or 0
        unique_classrooms = db.session.query(db.func.count(db.func.distinct(AttendanceRecord.classroom_name))).scalar() or 0
        unique_teachers = db.session.query(db.func.count(db.func.distinct(AttendanceRecord.teacher_name))).scalar() or 0

        return jsonify({
            'total_attendance_sessions': total_sessions,
            'total_student_recognitions': total_recognitions,
            'unique_classrooms': unique_classrooms,
            'unique_teachers': unique_teachers
        })

    except Exception as e:
        return jsonify({'error': f'Error fetching statistics: {str(e)}'}), 500

