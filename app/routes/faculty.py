from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename  # type: ignore
import os
from app.models import User, Subject, Mark, ReEvaluationRequest
from app import db
from app.utils.ocr import extract_text_from_image
from app.utils.nlp_eval import evaluate_answer
from app.models import OCRResult, Attendance
from datetime import datetime

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

faculty_bp = Blueprint('faculty', __name__, url_prefix='/faculty')

@faculty_bp.route('/dashboard')
@login_required
def dashboard():
    subjects = Subject.query.all()
    students = User.query.filter_by(role='student').all()
    marks = Mark.query.filter_by(evaluator_id=current_user.id).all()
    # Fetch re-evaluation requests for students evaluated by this faculty
    reevaluations = ReEvaluationRequest.query.join(Mark, ReEvaluationRequest.mark_id == Mark.id) \
        .filter(Mark.evaluator_id == current_user.id).all()
    return render_template('faculty_dashboard.html', user=current_user, subjects=subjects, students=students, marks=marks, reevaluations=reevaluations)

@faculty_bp.route('/upload', methods=['POST'])
@login_required
def upload():
    if 'answer_script' not in request.files:
        flash('No file part')
        return redirect(url_for('faculty.dashboard'))
    file = request.files['answer_script']
    student_id = request.form.get('student_id')
    subject_id = request.form.get('subject_id')
    present = request.form.get('present') == 'on'
    if file.filename == '':
        flash('No selected file')
        return redirect(url_for('faculty.dashboard'))
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        file.save(upload_path)
        # OCR processing
        ocr_text = extract_text_from_image(upload_path)
        # Save OCR result
        ocr_result = OCRResult(extracted_text=ocr_text, processed=False)
        db.session.add(ocr_result)
        # Attendance
        if student_id and subject_id:
            attendance = Attendance(student_id=student_id, subject_id=subject_id, present=present, timestamp=datetime.now())
            db.session.add(attendance)
        db.session.commit()
        flash('File uploaded and OCR processed successfully')
        return redirect(url_for('faculty.dashboard'))
    else:
        flash('Invalid file type')
        return redirect(url_for('faculty.dashboard'))

@faculty_bp.route('/evaluate', methods=['POST'])
@login_required
def evaluate():
    student_id = request.form.get('student_id')
    subject_id = request.form.get('subject_id')
    marks_obtained = request.form.get('marks_obtained')
    total_marks = request.form.get('total_marks')
    remarks = request.form.get('remarks')
    answer_script = request.form.get('answer_script')
    model_answer = request.form.get('model_answer')  # New: model answer for auto-eval
    # Fetch OCR result for this student/subject if available
    ocr_result = None
    if student_id and subject_id:
        ocr_result = OCRResult.query.join(Mark, OCRResult.mark_id == Mark.id).filter(Mark.student_id==student_id, Mark.subject_id==subject_id).first()
    auto_score = None
    if ocr_result and model_answer:
        auto_score = evaluate_answer(ocr_result.extracted_text, model_answer)
        ocr_result.auto_score = auto_score
        ocr_result.processed = True
        db.session.commit()
    if not (student_id and subject_id and marks_obtained and total_marks):
        flash('All fields are required')
        return redirect(url_for('faculty.dashboard'))
    mark = Mark(
        student_id=student_id,
        subject_id=subject_id,
        marks_obtained=marks_obtained,
        total_marks=total_marks,
        remarks=remarks,
        answer_script=answer_script,
        evaluator_id=current_user.id
    )
    db.session.add(mark)
    db.session.commit()
    flash(f'Marks submitted successfully. Auto-eval score: {auto_score if auto_score is not None else "N/A"}')
    return redirect(url_for('faculty.dashboard'))

@faculty_bp.route('/update_reevaluation/<int:req_id>', methods=['POST'])
@login_required
def update_reevaluation(req_id):
    req = ReEvaluationRequest.query.get(req_id)
    if not req:
        flash('Request not found')
        return redirect(url_for('faculty.dashboard'))
    if req.status != 'pending':
        flash('Request already processed')
        return redirect(url_for('faculty.dashboard'))
    new_status = request.form.get('status')  # approved or rejected
    new_marks = request.form.get('new_marks')
    new_remarks = request.form.get('new_remarks')
    if new_status not in ['approved', 'rejected']:
        flash('Invalid status')
        return redirect(url_for('faculty.dashboard'))
    # If approved and mark exists, update marks/remarks
    mark = Mark.query.get(req.mark_id)
    if new_status == 'approved' and mark:
        if new_marks:
            try:
                mark.marks_obtained = float(new_marks)
            except ValueError:
                flash('Invalid marks value')
                return redirect(url_for('faculty.dashboard'))
        if new_remarks:
            mark.remarks = new_remarks
    req.status = new_status
    db.session.commit()
    flash('Re-evaluation request updated')
    return redirect(url_for('faculty.dashboard'))
