import cv2
import numpy as np
import os
import pickle
from datetime import datetime
import sqlite3
from typing import List, Tuple, Dict, Optional
import insightface
from insightface.app import FaceAnalysis

class ArcFaceFacialRecognitionService:
    def __init__(self, db_path: str = 'src/database/app.db'):
        self.db_path = db_path
        
        # Initialize InsightFace app
        self.app = FaceAnalysis(providers=['CPUExecutionProvider'])
        self.app.prepare(ctx_id=0, det_size=(640, 640))
        
        self.model_path = 'src/models/arcface_model.pkl'
        self.encodings_path = 'src/models/arcface_encodings.pkl'
        
        # Create directories if they don't exist
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        
        # Load existing encodings if available
        self.face_encodings = {}
        self.load_encodings()
        
    def detect_and_extract_faces(self, image: np.ndarray) -> List[Dict]:
        """Detect faces and extract ArcFace embeddings"""
        try:
            faces = self.app.get(image)
            
            face_data = []
            for face in faces:
                # Extract face information
                bbox = face.bbox.astype(int)  # [x1, y1, x2, y2]
                embedding = face.embedding  # ArcFace embedding (512-dimensional)
                
                face_info = {
                    'bbox': bbox,
                    'embedding': embedding,
                    'landmark': face.landmark_2d_106 if hasattr(face, 'landmark_2d_106') else None,
                    'det_score': face.det_score
                }
                face_data.append(face_info)
                
            return face_data
            
        except Exception as e:
            print(f"Error in face detection: {e}")
            return []
    
    def enroll_student(self, image: np.ndarray, student_name: str, roll_number: str, class_name: str) -> Dict:
        """Enroll a new student with their face using ArcFace"""
        try:
            face_data = self.detect_and_extract_faces(image)
            
            if len(face_data) == 0:
                return {"success": False, "error": "No face detected in the image"}
            
            if len(face_data) > 1:
                return {"success": False, "error": "Multiple faces detected. Please use an image with only one face"}
            
            # Get the face embedding
            face_embedding = face_data[0]['embedding']
            
            # Save to database
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Check if student already exists
            cursor.execute("SELECT id FROM students WHERE roll_number = ?", (roll_number,))
            if cursor.fetchone():
                conn.close()
                return {"success": False, "error": "Student with this roll number already exists"}
            
            # Insert student record
            cursor.execute("""
                INSERT INTO students (name, roll_number, class_name, face_encoding, photo_path, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (student_name, roll_number, class_name, pickle.dumps(face_embedding), None, datetime.now()))
            
            student_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            # Update in-memory encodings
            self.face_encodings[student_id] = {
                'embedding': face_embedding,
                'name': student_name,
                'roll_number': roll_number,
                'class_name': class_name
            }
            
            # Save encodings to file
            self.save_encodings()
            
            return {
                "success": True, 
                "student_id": student_id,
                "message": f"Student {student_name} enrolled successfully with ArcFace"
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def load_encodings(self):
        """Load face encodings from database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("SELECT id, name, roll_number, class_name, face_encoding FROM students WHERE face_encoding IS NOT NULL AND is_active = 1")
            students = cursor.fetchall()
            conn.close()
            
            self.face_encodings = {}
            for student_id, name, roll_number, class_name, encoding_blob in students:
                try:
                    embedding = pickle.loads(encoding_blob)
                    self.face_encodings[student_id] = {
                        'embedding': embedding,
                        'name': name,
                        'roll_number': roll_number,
                        'class_name': class_name
                    }
                except Exception as e:
                    print(f"Error loading encoding for student {student_id}: {e}")
                    continue
                    
        except Exception as e:
            print(f"Error loading encodings: {e}")
    
    def save_encodings(self):
        """Save encodings to file for backup"""
        try:
            with open(self.encodings_path, 'wb') as f:
                pickle.dump(self.face_encodings, f)
        except Exception as e:
            print(f"Error saving encodings: {e}")
    
    def calculate_similarity(self, embedding1: np.ndarray, embedding2: np.ndarray) -> float:
        """Calculate cosine similarity between two ArcFace embeddings"""
        try:
            # Normalize embeddings
            embedding1 = embedding1 / np.linalg.norm(embedding1)
            embedding2 = embedding2 / np.linalg.norm(embedding2)
            
            # Calculate cosine similarity
            similarity = np.dot(embedding1, embedding2)
            
            # Convert to percentage (0-100)
            similarity_percentage = (similarity + 1) * 50  # Convert from [-1,1] to [0,100]
            
            return float(similarity_percentage)
            
        except Exception as e:
            print(f"Error calculating similarity: {e}")
            return 0.0
    
    def recognize_faces(self, image: np.ndarray, confidence_threshold: float = 70.0) -> Dict:
        """Recognize faces in an image using ArcFace"""
        try:
            face_data = self.detect_and_extract_faces(image)
            
            if len(face_data) == 0:
                return {
                    "success": True,
                    "recognized_students": [],
                    "unknown_faces": 0,
                    "total_faces": 0,
                    "face_locations": []
                }
            
            recognized_students = []
            unknown_faces = 0
            face_locations = []
            
            for face_info in face_data:
                bbox = face_info['bbox']  # [x1, y1, x2, y2]
                face_embedding = face_info['embedding']
                det_score = face_info['det_score']
                
                # Convert bbox to x, y, width, height format
                x, y, x2, y2 = bbox
                w, h = x2 - x, y2 - y
                
                face_locations.append({"x": int(x), "y": int(y), "width": int(w), "height": int(h)})
                
                # Find best match
                best_match_id = None
                best_similarity = 0
                
                for student_id, student_data in self.face_encodings.items():
                    similarity = self.calculate_similarity(face_embedding, student_data['embedding'])
                    
                    if similarity > best_similarity and similarity >= confidence_threshold:
                        best_similarity = similarity
                        best_match_id = student_id
                
                if best_match_id:
                    student_data = self.face_encodings[best_match_id]
                    recognized_students.append({
                        "student_id": best_match_id,
                        "name": student_data['name'],
                        "roll_number": student_data['roll_number'],
                        "class_name": student_data['class_name'],
                        "confidence": float(best_similarity),
                        "face_location": {"x": int(x), "y": int(y), "width": int(w), "height": int(h)},
                        "detection_score": float(det_score)
                    })
                else:
                    unknown_faces += 1
            
            return {
                "success": True,
                "recognized_students": recognized_students,
                "unknown_faces": unknown_faces,
                "total_faces": len(face_data),
                "face_locations": face_locations
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def find_best_match(self, face_embedding: np.ndarray, confidence_threshold: float) -> Dict:
        """Find the best matching student for a face embedding"""
        best_match_id = None
        best_similarity = 0
        
        for student_id, student_data in self.face_encodings.items():
            similarity = self.calculate_similarity(face_embedding, student_data['embedding'])
            
            if similarity > best_similarity and similarity >= confidence_threshold:
                best_similarity = similarity
                best_match_id = student_id
        
        if best_match_id:
            student_data = self.face_encodings[best_match_id]
            return {
                "student_id": best_match_id,
                "name": student_data['name'],
                "roll_number": student_data['roll_number'],
                "class_name": student_data['class_name'],
                "confidence": float(best_similarity)
            }
        
        return None

    def draw_face_boxes(self, image: np.ndarray, recognition_result: Dict) -> np.ndarray:
        """Draw bounding boxes and labels on the image"""
        annotated_image = image.copy()
        
        if not recognition_result.get("success"):
            return annotated_image
        
        # Draw boxes for recognized students
        for student in recognition_result.get("recognized_students", []):
            face_loc = student["face_location"]
            x, y, w, h = face_loc["x"], face_loc["y"], face_loc["width"], face_loc["height"]
            
            # Draw green box for recognized faces
            cv2.rectangle(annotated_image, (x, y), (x + w, y + h), (0, 255, 0), 2)
            
            # Add label with ArcFace confidence
            label = f"{student['name']} ({student['confidence']:.1f}%)"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
            cv2.rectangle(annotated_image, (x, y - label_size[1] - 10), 
                         (x + label_size[0], y), (0, 255, 0), -1)
            cv2.putText(annotated_image, label, (x, y - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            # Add detection score
            det_score_label = f"Det: {student.get('detection_score', 0):.2f}"
            cv2.putText(annotated_image, det_score_label, (x, y + h + 15), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
        
        # Draw boxes for unknown faces
        all_face_locations = recognition_result.get("face_locations", [])
        recognized_locations = [s["face_location"] for s in recognition_result.get("recognized_students", [])]
        
        for face_loc in all_face_locations:
            if face_loc not in recognized_locations:
                x, y, w, h = face_loc["x"], face_loc["y"], face_loc["width"], face_loc["height"]
                
                # Draw red box for unknown faces
                cv2.rectangle(annotated_image, (x, y), (x + w, y + h), (0, 0, 255), 2)
                cv2.putText(annotated_image, "Unknown", (x, y - 5), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        
        # Add timestamp and ArcFace watermark
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(annotated_image, f"ArcFace | {timestamp}", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        return annotated_image
    
    def get_students_by_class(self, class_name: str) -> List[Dict]:
        """Get all students in a specific class"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT id, name, roll_number, class_name, created_at 
                FROM students 
                WHERE class_name = ? AND is_active = 1
                ORDER BY name
            """, (class_name,))
            
            students = []
            for row in cursor.fetchall():
                students.append({
                    "id": row[0],
                    "name": row[1],
                    "roll_number": row[2],
                    "class_name": row[3],
                    "created_at": row[4]
                })
            
            conn.close()
            return students
            
        except Exception as e:
            print(f"Error getting students: {e}")
            return []
    
    def delete_student(self, student_id: int) -> bool:
        """Delete a student and update encodings"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("UPDATE students SET is_active = 0 WHERE id = ?", (student_id,))
            conn.commit()
            conn.close()
            
            # Remove from in-memory encodings
            if student_id in self.face_encodings:
                del self.face_encodings[student_id]
            
            # Save updated encodings
            self.save_encodings()
            
            return True
            
        except Exception as e:
            print(f"Error deleting student: {e}")
            return False
    
    def get_model_info(self) -> Dict:
        """Get information about the ArcFace model"""
        return {
            "model_name": "ArcFace (InsightFace)",
            "embedding_size": 512,
            "providers": self.app.models['detection'].providers if hasattr(self.app.models['detection'], 'providers') else ['CPUExecutionProvider'],
            "detection_size": (640, 640)
        }


    def recognize_faces_in_video(self, video_path: str, confidence_threshold: float = 50.0) -> Dict:
        """Process video file for face recognition with face deduplication"""
        try:
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                return {'success': False, 'error': 'Could not open video file'}
            
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            duration = frame_count / fps if fps > 0 else 0
            
            # Sample frames from video (every 2 seconds for better performance)
            sample_interval = max(1, int(fps * 2)) if fps > 0 else 60
            
            # Track unique students and unknown faces
            unique_recognized_students = {}  # student_id -> best recognition data
            unique_unknown_faces = []  # List of unique unknown face embeddings
            unknown_face_threshold = 0.6  # Similarity threshold for unknown face deduplication
            
            best_frame = None
            best_frame_score = 0
            frames_processed = 0
            total_faces_detected = 0
            
            frame_idx = 0
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Process every nth frame
                if frame_idx % sample_interval == 0:
                    frames_processed += 1
                    
                    # Detect faces in current frame
                    face_data = self.detect_and_extract_faces(frame)
                    total_faces_detected += len(face_data)
                    
                    if face_data:
                        # Update best frame based on number of recognized faces
                        frame_recognized_count = 0
                        
                        # Recognize faces in this frame
                        for face_info in face_data:
                            embedding = face_info['embedding']
                            bbox = face_info['bbox']
                            
                            # Find best match among enrolled students
                            best_match = self.find_best_match(embedding, confidence_threshold)
                            
                            if best_match:
                                student_id = best_match['student_id']
                                confidence = best_match['confidence']
                                frame_recognized_count += 1
                                
                                # Keep track of highest confidence for each unique student
                                if student_id not in unique_recognized_students or confidence > unique_recognized_students[student_id]['confidence']:
                                    # Convert bbox to x, y, width, height format
                                    x, y, x2, y2 = bbox
                                    w, h = x2 - x, y2 - y
                                    
                                    unique_recognized_students[student_id] = {
                                        'student_id': student_id,
                                        'name': best_match['name'],
                                        'roll_number': best_match['roll_number'],
                                        'class_name': best_match['class_name'],
                                        'confidence': confidence,
                                        'face_location': {"x": int(x), "y": int(y), "width": int(w), "height": int(h)},
                                        'frame_index': frame_idx
                                    }
                            else:
                                # Check if this unknown face is similar to any previously detected unknown faces
                                is_duplicate = False
                                for existing_unknown in unique_unknown_faces:
                                    similarity = self.calculate_similarity(embedding, existing_unknown['embedding'])
                                    if similarity > unknown_face_threshold * 100:  # Convert to percentage
                                        is_duplicate = True
                                        # Update with higher confidence if found
                                        if face_info['det_score'] > existing_unknown.get('det_score', 0):
                                            # Convert bbox to x, y, width, height format
                                            x, y, x2, y2 = bbox
                                            w, h = x2 - x, y2 - y
                                            
                                            existing_unknown.update({
                                                'face_location': {"x": int(x), "y": int(y), "width": int(w), "height": int(h)},
                                                'frame_index': frame_idx,
                                                'det_score': face_info['det_score']
                                            })
                                        break
                                
                                # If not a duplicate, add as new unknown face
                                if not is_duplicate:
                                    unique_unknown_faces.append({
                                        'embedding': embedding,
                                        'face_location': bbox.tolist(),
                                        'frame_index': frame_idx,
                                        'det_score': face_info['det_score']
                                    })
                        
                        # Update best frame based on recognition quality
                        frame_score = frame_recognized_count * 2 + len(face_data)  # Prioritize recognized faces
                        if frame_score > best_frame_score:
                            best_frame_score = frame_score
                            best_frame = frame.copy()
                
                frame_idx += 1
            
            cap.release()
            
            # Convert recognized students dict to list and remove embeddings from unknown faces
            recognized_students = list(unique_recognized_students.values())
            
            # Clean up unknown faces data (remove embeddings for response)
            cleaned_unknown_faces = []
            for unknown in unique_unknown_faces:
                cleaned_unknown_faces.append({
                    'face_location': unknown['face_location'],
                    'frame_index': unknown['frame_index']
                })
            
            # Use a frame with good face detection if no best frame was found
            if best_frame is None and frame_idx > 0:
                # Try to get a frame from the middle of the video
                middle_frame = frame_count // 2
                cap = cv2.VideoCapture(video_path)
                cap.set(cv2.CAP_PROP_POS_FRAMES, middle_frame)
                ret, best_frame = cap.read()
                cap.release()
            
            # Calculate unique face count
            unique_face_count = len(recognized_students) + len(cleaned_unknown_faces)
            
            return {
                'success': True,
                'total_faces': unique_face_count,  # Return unique faces count
                'recognized_students': recognized_students,
                'unknown_faces': len(cleaned_unknown_faces),  # Return count instead of list
                'unknown_face_details': cleaned_unknown_faces,  # Detailed unknown face info
                'best_frame': best_frame,
                'processing_info': {
                    'total_frames': frame_count,
                    'frames_processed': frames_processed,
                    'duration_seconds': duration,
                    'fps': fps,
                    'sample_interval': sample_interval,
                    'total_detections': total_faces_detected,
                    'unique_faces': unique_face_count
                }
            }
            
        except Exception as e:
            return {'success': False, 'error': f'Video processing error: {str(e)}'}

