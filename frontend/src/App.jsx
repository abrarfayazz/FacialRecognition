import { useState, useEffect, useCallback } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './components/ui/card'
import { Button } from './components/ui/button'
import { Input } from './components/ui/input'
import { Label } from './components/ui/label'
import { Slider } from './components/ui/slider'
import { Switch } from './components/ui/switch'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from './components/ui/tabs'
import { Badge } from './components/ui/badge'
import { Progress } from './components/ui/progress'
import { Textarea } from './components/ui/textarea'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from './components/ui/table'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from './components/ui/dialog'
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from './components/ui/alert-dialog'
import { Upload, Download, History, Settings, Users, School, User, Calendar, FileText, Trash2, Eye, BarChart3, Brain, Zap, Target, UserPlus, Camera, CheckCircle, XCircle, Clock, TrendingUp, UserCheck, GraduationCap, Image as ImageIcon } from 'lucide-react'
import { toast } from 'sonner'
import './App.css'

function App() {
  const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001/api'
  
  // Facial Recognition States (Main Feature)
  const [faceRecognitionFile, setFaceRecognitionFile] = useState(null)
  const [faceRecognitionPreview, setFaceRecognitionPreview] = useState(null)
  const [faceRecognitionLoading, setFaceRecognitionLoading] = useState(false)
  const [faceRecognitionResult, setFaceRecognitionResult] = useState(null)
  const [faceRecognitionConfidence, setFaceRecognitionConfidence] = useState([50])
  const [faceRecognitionClassroom, setFaceRecognitionClassroom] = useState('')
  const [faceRecognitionTeacher, setFaceRecognitionTeacher] = useState('')
  const [faceRecognitionNotes, setFaceRecognitionNotes] = useState('')
  
  // Student Enrollment States
  const [enrollmentFile, setEnrollmentFile] = useState(null)
  const [enrollmentPreview, setEnrollmentPreview] = useState(null)
  const [enrollmentName, setEnrollmentName] = useState('')
  const [enrollmentRollNumber, setEnrollmentRollNumber] = useState('')
  const [enrollmentClassName, setEnrollmentClassName] = useState('')
  const [enrollmentLoading, setEnrollmentLoading] = useState(false)
  
  // Class Management States
  const [classes, setClasses] = useState([])
  const [selectedClass, setSelectedClass] = useState('')
  const [classPhotos, setClassPhotos] = useState([])
  const [students, setStudents] = useState([])
  const [studentsLoading, setStudentsLoading] = useState(false)
  const [studentFilter, setStudentFilter] = useState('')
  const [studentSortBy, setStudentSortBy] = useState('name')
  const [studentSortOrder, setStudentSortOrder] = useState('asc')
  
  // Attendance History States
  const [attendanceHistory, setAttendanceHistory] = useState([])
  const [attendanceHistoryLoading, setAttendanceHistoryLoading] = useState(false)
  const [attendancePage, setAttendancePage] = useState(1)

  // Analytics States
  const [analytics, setAnalytics] = useState({
    faceRecognition: { total: 0, avgRecognized: 0, totalStudents: 0 },
    headDetection: { total: 0, avgHeads: 0, totalHeads: 0 },
    students: { total: 0, activeClasses: 0 }
  })

  const itemsPerPage = 10

  // Load data on component mount
  useEffect(() => {
    loadClasses()
    loadStudents()
    loadAttendanceHistory()
    loadAnalytics()
  }, [])

  // File handling for facial recognition
  const handleFaceRecognitionFileChange = useCallback((e) => {
    const selectedFile = e.target.files[0]
    if (selectedFile) {
      // Check file type
      const fileType = selectedFile.type
      const isVideo = fileType.startsWith('video/')
      const isImage = fileType.startsWith('image/')
      
      if (!isVideo && !isImage) {
        toast.error('Please select an image or video file')
        return
      }
      
      setFaceRecognitionFile(selectedFile)
      const reader = new FileReader()
      reader.onload = (e) => setFaceRecognitionPreview(e.target.result)
      reader.readAsDataURL(selectedFile)
    }
  }, [])

  // File handling for student enrollment
  const handleEnrollmentFileChange = useCallback((e) => {
    const selectedFile = e.target.files[0]
    if (selectedFile) {
      setEnrollmentFile(selectedFile)
      const reader = new FileReader()
      reader.onload = (e) => setEnrollmentPreview(e.target.result)
      reader.readAsDataURL(selectedFile)
    }
  }, [])



  // Facial Recognition API call
  const recognizeFaces = async () => {
    if (!faceRecognitionFile || !faceRecognitionClassroom || !faceRecognitionTeacher) {
      toast.error('Please fill all required fields and select a file')
      return
    }

    setFaceRecognitionLoading(true)
    const formData = new FormData()
    formData.append('file', faceRecognitionFile)
    formData.append('confidence', faceRecognitionConfidence[0])
    formData.append('classroom_name', faceRecognitionClassroom)
    formData.append('teacher_name', faceRecognitionTeacher)
    formData.append('notes', faceRecognitionNotes)

    try {
      const response = await fetch(`${API_BASE_URL}/facial-recognition/recognize`, {
        method: 'POST',
        body: formData,
      })

      if (response.ok) {
        const data = await response.json()
        setFaceRecognitionResult(data)
        toast.success(`Recognition completed! Found ${data.recognized_students.length} students out of ${data.total_faces} faces`)
        loadAttendanceHistory()
        loadAnalytics()
      } else {
        const errorData = await response.json()
        toast.error(errorData.error || 'Recognition failed')
      }
    } catch (error) {
      toast.error('Network error occurred')
    } finally {
      setFaceRecognitionLoading(false)
    }
  }

  // Student Enrollment API call
  const enrollStudent = async () => {
    if (!enrollmentFile || !enrollmentName || !enrollmentRollNumber || !enrollmentClassName) {
      toast.error('Please fill all required fields and select a photo')
      return
    }

    setEnrollmentLoading(true)
    const formData = new FormData()
    formData.append('file', enrollmentFile)
    formData.append('name', enrollmentName)
    formData.append('roll_number', enrollmentRollNumber)
    formData.append('class_name', enrollmentClassName)

    try {
      const response = await fetch(`${API_BASE_URL}/facial-recognition/enroll`, {
        method: 'POST',
        body: formData,
      })

      if (response.ok) {
        const data = await response.json()
        toast.success(`Student ${enrollmentName} enrolled successfully!`)
        setEnrollmentFile(null)
        setEnrollmentPreview(null)
        setEnrollmentName('')
        setEnrollmentRollNumber('')
        setEnrollmentClassName('')
        loadStudents()
        loadClasses()
        loadAnalytics()
      } else {
        const errorData = await response.json()
        toast.error(errorData.error || 'Enrollment failed')
      }
    } catch (error) {
      toast.error('Network error occurred')
    } finally {
      setEnrollmentLoading(false)
    }
  }

  const loadClasses = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/facial-recognition/classes`)
      if (response.ok) {
        const data = await response.json()
        setClasses(data.classes || [])
      }
    } catch (error) {
      console.error('Failed to load classes:', error)
    }
  }

  // Load students
  const loadStudents = async (classFilter = studentFilter, sortBy = studentSortBy, sortOrder = studentSortOrder) => {
    setStudentsLoading(true)
    try {
      const params = new URLSearchParams()
      if (classFilter) params.append('class_name', classFilter)
      params.append('sort_by', sortBy)
      params.append('sort_order', sortOrder)
      
      const response = await fetch(`${API_BASE_URL}/facial-recognition/students?${params}`)
      if (response.ok) {
        const data = await response.json()
        setStudents(data.students || [])
      }
    } catch (error) {
      console.error('Failed to load students:', error)
    } finally {
      setStudentsLoading(false)
    }
  }

  // Load class photos
  const loadClassPhotos = async (className) => {
    try {
      const response = await fetch(`${API_BASE_URL}/facial-recognition/class/${className}/photos`)
      if (response.ok) {
        const data = await response.json()
        setClassPhotos(data.students || [])
      }
    } catch (error) {
      console.error('Failed to load class photos:', error)
    }
  }

  // Load attendance history
  const loadAttendanceHistory = async () => {
    setAttendanceHistoryLoading(true)
    try {
      const response = await fetch(`${API_BASE_URL}/facial-recognition/attendance/history`)
      if (response.ok) {
        const data = await response.json()
        setAttendanceHistory(data.history || [])
      }
    } catch (error) {
      console.error('Failed to load attendance history:', error)
    } finally {
      setAttendanceHistoryLoading(false)
    }
  }

  // Load analytics
  const loadAnalytics = async () => {
    try {
      const [attendanceResponse, studentResponse] = await Promise.all([
        fetch(`${API_BASE_URL}/facial-recognition/attendance/history`),
        fetch(`${API_BASE_URL}/facial-recognition/students`)
      ])

      const attendanceData = attendanceResponse.ok ? await attendanceResponse.json() : {}
      const studentData = studentResponse.ok ? await studentResponse.json() : {}

      setAnalytics({
        faceRecognition: {
          total: attendanceData.history?.length || 0,
          avgRecognized: attendanceData.history?.reduce((acc, record) => acc + record.recognized_students, 0) / (attendanceData.history?.length || 1) || 0,
          totalStudents: studentData.total || 0
        },
        students: { total: studentData.total || 0, activeClasses: classes.length }
      })
    } catch (error) {
      console.error('Failed to load analytics:', error)
    }
  }

  // Delete student
  const deleteStudent = async (studentId) => {
    try {
      const response = await fetch(`${API_BASE_URL}/facial-recognition/student/delete/${studentId}`, {
        method: 'DELETE'
      })
      if (response.ok) {
        toast.success('Student deleted successfully')
        loadStudents()
        loadClasses()
        loadAnalytics()
      } else {
        toast.error('Failed to delete student')
      }
    } catch (error) {
      toast.error('Network error occurred')
    }
  }

  // Delete attendance record
  const deleteAttendanceRecord = async (attendanceId) => {
    try {
      const response = await fetch(`${API_BASE_URL}/facial-recognition/attendance/delete/${attendanceId}`, {
        method: 'DELETE'
      })
      if (response.ok) {
        toast.success('Attendance record deleted successfully')
        loadAttendanceHistory()
        loadAnalytics()
      } else {
        toast.error('Failed to delete attendance record')
      }
    } catch (error) {
      toast.error('Network error occurred')
    }
  }

  // Export functions
  const exportAttendanceCSV = async (className) => {
    try {
      const response = await fetch(`${API_BASE_URL}/facial-recognition/attendance/export/class/${className}`)
      if (response.ok) {
        const blob = await response.blob()
        const url = window.URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `${className}_attendance_${new Date().toISOString().split('T')[0]}.csv`
        document.body.appendChild(a)
        a.click()
        window.URL.revokeObjectURL(url)
        document.body.removeChild(a)
        toast.success('Attendance exported successfully')
      } else {
        toast.error('Failed to export data')
      }
    } catch (error) {
      toast.error('Network error occurred')
    }
  }

  // Handle class selection
  const handleClassSelection = (className) => {
    setSelectedClass(className)
    loadClassPhotos(className)
  }

  // Pagination helpers
  const paginateData = (data, page) => {
    const startIndex = (page - 1) * itemsPerPage
    return data.slice(startIndex, startIndex + itemsPerPage)
  }

  const totalPages = (data) => Math.ceil(data.length / itemsPerPage)

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-white to-purple-50">
      <div className="container mx-auto p-6">
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent mb-2">
            AI Classroom Management System
          </h1>
          <p className="text-gray-600 text-lg">
            Advanced Facial Recognition & Head Detection for Smart Attendance
          </p>
        </div>

        <Tabs defaultValue="facial-recognition" className="w-full">
          <TabsList className="grid w-full grid-cols-6 mb-6">
            <TabsTrigger value="facial-recognition" className="flex items-center gap-2">
              <UserCheck className="w-4 h-4" />
              Face Recognition
            </TabsTrigger>
            <TabsTrigger value="enrollment" className="flex items-center gap-2">
              <UserPlus className="w-4 h-4" />
              Student Enrollment
            </TabsTrigger>
            <TabsTrigger value="class-management" className="flex items-center gap-2">
              <GraduationCap className="w-4 h-4" />
              Class Management
            </TabsTrigger>
            <TabsTrigger value="attendance-records" className="flex items-center gap-2">
              <Calendar className="w-4 h-4" />
              Attendance Records
            </TabsTrigger>
            <TabsTrigger value="analytics" className="flex items-center gap-2">
              <BarChart3 className="w-4 h-4" />
              Analytics
            </TabsTrigger>
          </TabsList>

          {/* Facial Recognition Tab (Main Feature) */}
          <TabsContent value="facial-recognition">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Upload Section */}
              <Card className="lg:col-span-2">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Upload className="w-5 h-5" />
                    Upload Classroom Photo
                  </CardTitle>
                  <CardDescription>
                    Upload a classroom photo to recognize students and record attendance
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-blue-400 transition-colors">
                    <input
                      type="file"
                      accept="image/*,video/*,.mp4,.avi,.mov"
                      onChange={handleFaceRecognitionFileChange}
                      className="hidden"
                      id="face-recognition-upload"
                    />
                    <label htmlFor="face-recognition-upload" className="cursor-pointer">
                      <div className="flex flex-col items-center gap-2">
                        <Camera className="w-12 h-12 text-gray-400" />
                        <p className="text-sm text-gray-600">
                          Click to upload classroom photo or video or drag and drop
                        </p>
                        <p className="text-xs text-gray-400">Images: PNG, JPG | Videos: MP4, AVI, MOV (up to 10MB)</p>
                      </div>
                    </label>
                  </div>

                  {faceRecognitionPreview && (
                    <div className="mt-4">
                      <img
                        src={faceRecognitionPreview}
                        alt="Preview"
                        className="max-w-full h-48 object-contain mx-auto rounded-lg border"
                      />
                    </div>
                  )}

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <Label htmlFor="face-classroom">Classroom Name *</Label>
                      <Input
                        id="face-classroom"
                        placeholder="e.g., Grade 10 Math"
                        value={faceRecognitionClassroom}
                        onChange={(e) => setFaceRecognitionClassroom(e.target.value)}
                      />
                    </div>
                    <div>
                      <Label htmlFor="face-teacher">Teacher Name *</Label>
                      <Input
                        id="face-teacher"
                        placeholder="e.g., Mr. Smith"
                        value={faceRecognitionTeacher}
                        onChange={(e) => setFaceRecognitionTeacher(e.target.value)}
                      />
                    </div>
                  </div>
                  <div>
                    <Label htmlFor="face-notes">Notes (Optional)</Label>
                    <Textarea
                      id="face-notes"
                      placeholder="Add any relevant notes for this attendance session"
                      value={faceRecognitionNotes}
                      onChange={(e) => setFaceRecognitionNotes(e.target.value)}
                    />
                  </div>
                  <div>
                    <Label htmlFor="confidence-slider">Confidence Threshold: {faceRecognitionConfidence[0]}%</Label>
                    <Slider
                      id="confidence-slider"
                      min={0}
                      max={100}
                      step={1}
                      value={faceRecognitionConfidence}
                      onValueChange={setFaceRecognitionConfidence}
                    />
                  </div>
                  <Button
                    onClick={recognizeFaces}
                    disabled={faceRecognitionLoading}
                    className="w-full"
                  >
                    {faceRecognitionLoading ? 'Processing...' : 'Recognize Faces'}
                  </Button>
                </CardContent>
              </Card>

              {/* Recognition Results */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Brain className="w-5 h-5" />
                    Recognition Results
                  </CardTitle>
                  <CardDescription>Details of recognized students and attendance</CardDescription>
                </CardHeader>
                <CardContent>
                  {faceRecognitionResult ? (
                    <div className="space-y-4">
                      <p>Total Faces Detected: {faceRecognitionResult.total_faces}</p>
                      <p>Students Recognized: {faceRecognitionResult.recognized_students.length}</p>
                      <p>Attendance Recorded: {faceRecognitionResult.attendance_recorded ? 'Yes' : 'No'}</p>
                      {faceRecognitionResult.recognized_students.length > 0 && (
                        <div>
                          <h3 className="font-semibold mb-2">Recognized Students:</h3>
                          <ul className="list-disc pl-5">
                            {faceRecognitionResult.recognized_students.map((student, index) => (
                              <li key={index}>{student.name} (Roll No: {student.roll_number})</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {faceRecognitionResult.unrecognized_faces > 0 && (
                        <p className="text-red-500">Unrecognized Faces: {faceRecognitionResult.unrecognized_faces}</p>
                      )}
                    </div>
                  ) : (
                    <p className="text-gray-500">Upload a photo and click Recognize Faces to see results.</p>
                  )}
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* Student Enrollment Tab */}
          <TabsContent value="enrollment">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <UserPlus className="w-5 h-5" />
                  Enroll New Student
                </CardTitle>
                <CardDescription>Add a new student to the system for facial recognition</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-blue-400 transition-colors">
                  <input
                    type="file"
                    accept="image/*"
                    onChange={handleEnrollmentFileChange}
                    className="hidden"
                    id="enrollment-upload"
                  />
                  <label htmlFor="enrollment-upload" className="cursor-pointer">
                    <div className="flex flex-col items-center gap-2">
                      <ImageIcon className="w-12 h-12 text-gray-400" />
                      <p className="text-sm text-gray-600">
                        Click to upload student photo or drag and drop
                      </p>
                      <p className="text-xs text-gray-400">PNG, JPG up to 5MB</p>
                    </div>
                  </label>
                </div>

                {enrollmentPreview && (
                  <div className="mt-4">
                    <img
                      src={enrollmentPreview}
                      alt="Enrollment Preview"
                      className="max-w-full h-48 object-contain mx-auto rounded-lg border"
                    />
                  </div>
                )}

                <Input
                  placeholder="Student Name *"
                  value={enrollmentName}
                  onChange={(e) => setEnrollmentName(e.target.value)}
                />
                <Input
                  placeholder="Roll Number *"
                  value={enrollmentRollNumber}
                  onChange={(e) => setEnrollmentRollNumber(e.target.value)}
                />
                <Input
                  placeholder="Class Name *"
                  value={enrollmentClassName}
                  onChange={(e) => setEnrollmentClassName(e.target.value)}
                />
                <Button
                  onClick={enrollStudent}
                  disabled={enrollmentLoading}
                  className="w-full"
                >
                  {enrollmentLoading ? 'Enrolling...' : 'Enroll Student'}
                </Button>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Class Management Tab */}
          <TabsContent value="class-management">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <School className="w-5 h-5" />
                  Class & Student Management
                </CardTitle>
                <CardDescription>View and manage classes and enrolled students</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center space-x-2">
                  <Label htmlFor="class-select">Select Class:</Label>
                  <Select onValueChange={handleClassSelection} value={selectedClass}>
                    <SelectTrigger className="w-[180px]">
                      <SelectValue placeholder="Select a class" />
                    </SelectTrigger>
                    <SelectContent>
                      {classes.map((cls) => (
                        <SelectItem key={cls} value={cls}>
                          {cls}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <Input
                    placeholder="Filter students by name/roll no."
                    value={studentFilter}
                    onChange={(e) => setStudentFilter(e.target.value)}
                    className="flex-grow"
                  />
                  <Button onClick={() => loadStudents(selectedClass, studentSortBy, studentSortOrder)}>Apply Filter</Button>
                </div>

                <div className="flex items-center space-x-2">
                  <Label htmlFor="sort-by">Sort By:</Label>
                  <Select onValueChange={(value) => {
                    setStudentSortBy(value)
                    loadStudents(selectedClass, value, studentSortOrder)
                  }} value={studentSortBy}>
                    <SelectTrigger className="w-[120px]">
                      <SelectValue placeholder="Sort By" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="name">Name</SelectItem>
                      <SelectItem value="roll_number">Roll Number</SelectItem>
                    </SelectContent>
                  </Select>
                  <Label htmlFor="sort-order">Order:</Label>
                  <Select onValueChange={(value) => {
                    setStudentSortOrder(value)
                    loadStudents(selectedClass, studentSortBy, value)
                  }} value={studentSortOrder}>
                    <SelectTrigger className="w-[120px]">
                      <SelectValue placeholder="Order" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="asc">Ascending</SelectItem>
                      <SelectItem value="desc">Descending</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                {studentsLoading ? (
                  <p>Loading students...</p>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Photo</TableHead>
                        <TableHead>Name</TableHead>
                        <TableHead>Roll Number</TableHead>
                        <TableHead>Class</TableHead>
                        <TableHead>Actions</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {students.length > 0 ? (
                        students.map((student) => (
                          <TableRow key={student.id}>
                            <TableCell>
                              {student.thumbnail ? (
                                <img src={student.thumbnail} alt={student.name} className="w-16 h-16 object-cover rounded-full" />
                              ) : (
                                <div className="w-16 h-16 bg-gray-200 rounded-full flex items-center justify-center">
                                  <User className="w-8 h-8 text-gray-400" />
                                </div>
                              )}
                            </TableCell>
                            <TableCell>{student.name}</TableCell>
                            <TableCell>{student.roll_number}</TableCell>
                            <TableCell>{student.class_name}</TableCell>
                            <TableCell>
                              <AlertDialog>
                                <AlertDialogTrigger asChild>
                                  <Button variant="destructive" size="sm">
                                    <Trash2 className="w-4 h-4 mr-2" /> Delete
                                  </Button>
                                </AlertDialogTrigger>
                                <AlertDialogContent>
                                  <AlertDialogHeader>
                                    <AlertDialogTitle>Are you absolutely sure?</AlertDialogTitle>
                                    <AlertDialogDescription>
                                      This action cannot be undone. This will permanently delete the student's data.
                                    </AlertDialogDescription>
                                  </AlertDialogHeader>
                                  <AlertDialogFooter>
                                    <AlertDialogCancel>Cancel</AlertDialogCancel>
                                    <AlertDialogAction onClick={() => deleteStudent(student.id)}>Delete</AlertDialogAction>
                                  </AlertDialogFooter>
                                </AlertDialogContent>
                              </AlertDialog>
                            </TableCell>
                          </TableRow>
                        ))
                      ) : (
                        <TableRow>
                          <TableCell colSpan="5" className="text-center">No students found.</TableCell>
                        </TableRow>
                      )}
                    </TableBody>
                  </Table>
                )}

                {selectedClass && classPhotos.length > 0 && (
                  <div className="mt-6">
                    <h3 className="text-lg font-semibold mb-3">Photos for {selectedClass}</h3>
                    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
                      {classPhotos.map((photo, index) => (
                        <Card key={index} className="overflow-hidden">
                          {photo.thumbnail ? (
                            <img src={photo.thumbnail} alt={photo.name} className="w-full h-32 object-cover" />
                          ) : (
                            <div className="w-full h-32 bg-gray-200 flex items-center justify-center">
                              <User className="w-8 h-8 text-gray-400" />
                            </div>
                          )}
                          <CardContent className="p-2 text-center text-sm">
                            {photo.name}
                          </CardContent>
                        </Card>
                      ))}
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Attendance Records Tab */}
          <TabsContent value="attendance-records">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <History className="w-5 h-5" />
                  Attendance History
                </CardTitle>
                <CardDescription>View and manage past attendance records</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex justify-end mb-4">
                  <Select onValueChange={exportAttendanceCSV}>
                    <SelectTrigger className="w-[200px]">
                      <SelectValue placeholder="Export Attendance CSV" />
                    </SelectTrigger>
                    <SelectContent>
                      {classes.map((cls) => (
                        <SelectItem key={cls} value={cls}>
                          {cls}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                {attendanceHistoryLoading ? (
                  <p>Loading attendance history...</p>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Date</TableHead>
                        <TableHead>Classroom</TableHead>
                        <TableHead>Teacher</TableHead>
                        <TableHead>Recognized Students</TableHead>
                        <TableHead>Total Faces</TableHead>
                        <TableHead>Notes</TableHead>
                        <TableHead>Actions</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {paginateData(attendanceHistory, attendancePage).length > 0 ? (
                        paginateData(attendanceHistory, attendancePage).map((record) => (
                          <TableRow key={record.id}>
                            <TableCell>{new Date(record.timestamp).toLocaleString()}</TableCell>
                            <TableCell>{record.classroom_name}</TableCell>
                            <TableCell>{record.teacher_name}</TableCell>
                            <TableCell>{record.recognized_students.length}</TableCell>
                            <TableCell>{record.total_faces}</TableCell>
                            <TableCell>{record.notes || '-'}</TableCell>
                            <TableCell>
                              <div className="flex space-x-2">
                                <Dialog>
                                  <DialogTrigger asChild>
                                    <Button variant="outline" size="sm">
                                      <Eye className="w-4 h-4 mr-2" /> View
                                    </Button>
                                  </DialogTrigger>
                                <DialogContent className="sm:max-w-[425px]">
                                  <DialogHeader>
                                    <DialogTitle>Attendance Details</DialogTitle>
                                    <DialogDescription>
                                      Details for attendance record on {new Date(record.timestamp).toLocaleDateString()}
                                    </DialogDescription>
                                  </DialogHeader>
                                  <div className="grid gap-4 py-4">
                                    <div className="grid grid-cols-4 items-center gap-4">
                                      <Label className="text-right">Classroom:</Label>
                                      <span className="col-span-3">{record.classroom_name}</span>
                                    </div>
                                    <div className="grid grid-cols-4 items-center gap-4">
                                      <Label className="text-right">Teacher:</Label>
                                      <span className="col-span-3">{record.teacher_name}</span>
                                    </div>
                                    <div className="grid grid-cols-4 items-center gap-4">
                                      <Label className="text-right">Date:</Label>
                                      <span className="col-span-3">{new Date(record.timestamp).toLocaleString()}</span>
                                    </div>
                                    <div className="grid grid-cols-4 items-center gap-4">
                                      <Label className="text-right">Total Faces:</Label>
                                      <span className="col-span-3">{record.total_faces}</span>
                                    </div>
                                    <div className="grid grid-cols-4 items-center gap-4">
                                      <Label className="text-right">Recognized:</Label>
                                      <span className="col-span-3">{record.recognized_students.length}</span>
                                    </div>
                                    {record.recognized_students.length > 0 && (
                                      <div className="grid grid-cols-4 items-start gap-4">
                                        <Label className="text-right">Students:</Label>
                                        <ul className="col-span-3 list-disc pl-5">
                                          {record.recognized_students.map((student, idx) => (
                                            <li key={idx}>{student.name} (Roll No: {student.roll_number})</li>
                                          ))}
                                        </ul>
                                      </div>
                                    )}
                                    <div className="grid grid-cols-4 items-center gap-4">
                                      <Label className="text-right">Notes:</Label>
                                      <span className="col-span-3">{record.notes || '-'}</span>
                                    </div>
                                  </div>
                                </DialogContent>
                              </Dialog>
                              <AlertDialog>
                                <AlertDialogTrigger asChild>
                                  <Button variant="destructive" size="sm">
                                    <Trash2 className="w-4 h-4 mr-2" /> Delete
                                  </Button>
                                </AlertDialogTrigger>
                                <AlertDialogContent>
                                  <AlertDialogHeader>
                                    <AlertDialogTitle>Delete Attendance Record?</AlertDialogTitle>
                                    <AlertDialogDescription>
                                      This action cannot be undone. This will permanently delete this attendance record and all associated data.
                                    </AlertDialogDescription>
                                  </AlertDialogHeader>
                                  <AlertDialogFooter>
                                    <AlertDialogCancel>Cancel</AlertDialogCancel>
                                    <AlertDialogAction onClick={() => deleteAttendanceRecord(record.id)}>Delete</AlertDialogAction>
                                  </AlertDialogFooter>
                                </AlertDialogContent>
                              </AlertDialog>
                            </div>
                            </TableCell>
                          </TableRow>
                        ))
                      ) : (
                        <TableRow>
                          <TableCell colSpan="7" className="text-center">No attendance records found.</TableCell>
                        </TableRow>
                      )}
                    </TableBody>
                  </Table>
                )}
                <div className="flex justify-center space-x-2 mt-4">
                  <Button
                    onClick={() => setAttendancePage(prev => Math.max(prev - 1, 1))}
                    disabled={attendancePage === 1}
                  >
                    Previous
                  </Button>
                  <Button
                    onClick={() => setAttendancePage(prev => Math.min(prev + 1, totalPages(attendanceHistory)))}
                    disabled={attendancePage === totalPages(attendanceHistory)}
                  >
                    Next
                  </Button>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Analytics Tab */}
          <TabsContent value="analytics">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <BarChart3 className="w-5 h-5" />
                    Facial Recognition Stats
                  </CardTitle>
                  <CardDescription>Overview of facial recognition performance</CardDescription>
                </CardHeader>
                <CardContent className="space-y-2">
                  <div className="flex justify-between">
                    <span>Total Recognition Runs:</span>
                    <Badge>{analytics.faceRecognition.total}</Badge>
                  </div>
                  <div className="flex justify-between">
                    <span>Avg. Students Recognized per Run:</span>
                    <Badge>{analytics.faceRecognition.avgRecognized.toFixed(2)}</Badge>
                  </div>
                  <div className="flex justify-between">
                    <span>Total Enrolled Students:</span>
                    <Badge>{analytics.faceRecognition.totalStudents}</Badge>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Users className="w-5 h-5" />
                    Student Overview
                  </CardTitle>
                  <CardDescription>Summary of student data</CardDescription>
                </CardHeader>
                <CardContent className="space-y-2">
                  <div className="flex justify-between">
                    <span>Total Students Enrolled:</span>
                    <Badge>{analytics.students.total}</Badge>
                  </div>
                  <div className="flex justify-between">
                    <span>Active Classes:</span>
                    <Badge>{analytics.students.activeClasses}</Badge>
                  </div>
                </CardContent>
              </Card>
            </div>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  )
}

export default App


