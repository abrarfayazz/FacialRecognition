import cv2
import numpy as np
import os
import pickle
from datetime import datetime
import sqlite3
from typing import List, Tuple, Dict, Optional

class FacialRecognitionService:
    def __init__(self, db_path: str = 'src/database/app.db'):
        self.db_path = db_path
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        self.model_path = 'src/models/face_model.pkl'
        self.encodings_path = 'src/models/face_encodings.pkl'
        
        # Create directories if they don't exist
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        
        # Load existing encodings if available
        self.face_encodings = {}
        self.load_encodings()
        
    def detect_faces(self, image: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Detect faces in an image and return bounding boxes"""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray, 
            scaleFactor=1.1, 
            minNeighbors=5, 
            minSize=(30, 30)
        )
        return faces.tolist()
    
    def extract_face_features(self, image: np.ndarray, face_box: Tuple[int, int, int, int]) -> np.ndarray:
        """Extract simple face features using histogram"""
        x, y, w, h = face_box
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        face_roi = gray[y:y+h, x:x+w]
        
        # Resize face to standard size
        face_roi = cv2.resize(face_roi, (100, 100))
        
        # Calculate histogram as simple feature
        hist = cv2.calcHist([face_roi], [0], None, [256], [0, 256])
        hist = cv2.normalize(hist, hist).flatten()
        
        return hist
    
    def enroll_student(self, image: np.ndarray, student_name: str, roll_number: str, class_name: str) -> Dict:
        """Enroll a new student with their face"""
        try:
            faces = self.detect_faces(image)
            
            if len(faces) == 0:
                return {"success": False, "error": "No face detected in the image"}
            
            if len(faces) > 1:
                return {"success": False, "error": "Multiple faces detected. Please use an image with only one face"}
            
            # Extract face features
            face_features = self.extract_face_features(image, faces[0])
            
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
                INSERT INTO students (name, roll_number, class_name, face_encoding, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (student_name, roll_number, class_name, pickle.dumps(face_features), datetime.now()))
            
            student_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            # Update in-memory encodings
            self.face_encodings[student_id] = {
                'features': face_features,
                'name': student_name,
                'roll_number': roll_number,
                'class_name': class_name
            }
            
            # Save encodings to file
            self.save_encodings()
            
            return {
                "success": True, 
                "student_id": student_id,
                "message": f"Student {student_name} enrolled successfully"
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
                    features = pickle.loads(encoding_blob)
                    self.face_encodings[student_id] = {
                        'features': features,
                        'name': name,
                        'roll_number': roll_number,
                        'class_name': class_name
                    }
                except:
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
    
    def compare_faces(self, features1: np.ndarray, features2: np.ndarray) -> float:
        """Compare two face feature vectors using correlation"""
        try:
            # Normalize features
            features1 = features1 / (np.linalg.norm(features1) + 1e-7)
            features2 = features2 / (np.linalg.norm(features2) + 1e-7)
            
            # Calculate correlation coefficient
            correlation = np.corrcoef(features1, features2)[0, 1]
            
            # Convert to similarity score (0-100)
            similarity = max(0, correlation * 100)
            return similarity
            
        except:
            return 0.0
    
    def recognize_faces(self, image: np.ndarray, confidence_threshold: float = 50.0) -> Dict:
        """Recognize faces in an image"""
        try:
            faces = self.detect_faces(image)
            
            if len(faces) == 0:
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
            
            for face_box in faces:
                x, y, w, h = face_box
                face_locations.append({"x": x, "y": y, "width": w, "height": h})
                
                # Extract face features
                face_features = self.extract_face_features(image, face_box)
                
                # Find best match
                best_match_id = None
                best_similarity = 0
                
                for student_id, student_data in self.face_encodings.items():
                    similarity = self.compare_faces(face_features, student_data['features'])
                    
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
                        "face_location": {"x": x, "y": y, "width": w, "height": h}
                    })
                else:
                    unknown_faces += 1
            
            return {
                "success": True,
                "recognized_students": recognized_students,
                "unknown_faces": unknown_faces,
                "total_faces": len(faces),
                "face_locations": face_locations
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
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
            
            # Add label
            label = f"{student['name']} ({student['confidence']:.1f}%)"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
            cv2.rectangle(annotated_image, (x, y - label_size[1] - 10), 
                         (x + label_size[0], y), (0, 255, 0), -1)
            cv2.putText(annotated_image, label, (x, y - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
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
        
        # Add timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(annotated_image, timestamp, (10, 30), 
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

