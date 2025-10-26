from . import db
from flask_login import UserMixin

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(512), nullable=False)
    role = db.Column(db.String(16), nullable=False)  # student, faculty, hod
    name = db.Column(db.String(128))
    roll_number = db.Column(db.String(32))
    department = db.Column(db.String(64))
    is_active = db.Column(db.Boolean, default=True)
    employee_id = db.Column(db.String(64), unique=True, nullable=True)  # for faculty login

class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    code = db.Column(db.String(16), unique=True, nullable=False)

class Mark(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'))
    marks_obtained = db.Column(db.Float)
    total_marks = db.Column(db.Float)
    remarks = db.Column(db.String(256))
    answer_script = db.Column(db.String(256))  # file path
    evaluator_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    message = db.Column(db.String(256))
    is_read = db.Column(db.Boolean, default=False)

class ReEvaluationRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    mark_id = db.Column(db.Integer, db.ForeignKey('mark.id', ondelete='CASCADE'))
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    status = db.Column(db.String(32), default='pending')
    reason = db.Column(db.String(256))

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'))
    present = db.Column(db.Boolean, default=False)
    timestamp = db.Column(db.DateTime)

class OCRResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    mark_id = db.Column(db.Integer, db.ForeignKey('mark.id', ondelete='CASCADE'))
    extracted_text = db.Column(db.Text)
    processed = db.Column(db.Boolean, default=False)
    auto_score = db.Column(db.Float)
    feedback = db.Column(db.Text)
    is_model = db.Column(db.Boolean, default=False)
    original_filename = db.Column(db.String(255))
    mark = db.relationship('Mark', backref='ocr_results', passive_deletes=True)

