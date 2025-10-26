from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename  # type: ignore
import os
from app.models import User, Subject, Mark, ReEvaluationRequest, Notification
from app import db
from app.utils.ocr import extract_text  # removed extract_text_from_image
from app.utils.nlp_eval import evaluate_answer
from app.models import OCRResult, Attendance
from datetime import datetime
from sqlalchemy import desc  # type: ignore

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
    reevaluations = ReEvaluationRequest.query.join(Mark, ReEvaluationRequest.mark_id == Mark.id) \
        .filter(Mark.evaluator_id == current_user.id).all()
    # Student OCR results (exclude model entries)
    student_ocr_results = {r.mark_id: r for r in OCRResult.query.join(Mark, OCRResult.mark_id == Mark.id) \
        .filter(Mark.evaluator_id == current_user.id, OCRResult.is_model == False).all()}
    # Latest model answer OCR per subject (could be tied to dummy mark with student_id NULL)
    model_subject_map = {}
    model_entries = OCRResult.query.join(Mark, OCRResult.mark_id == Mark.id) \
        .filter(Mark.evaluator_id == current_user.id, OCRResult.is_model == True).order_by(desc(OCRResult.id)).all()
    for entry in model_entries:
        subj_id = entry.mark.subject_id if entry.mark else None
        if subj_id and subj_id not in model_subject_map:
            model_subject_map[subj_id] = entry
    return render_template('faculty_dashboard.html', user=current_user, subjects=subjects, students=students, marks=marks, reevaluations=reevaluations, ocr_results=student_ocr_results, model_subject_map=model_subject_map)

@faculty_bp.route('/upload', methods=['POST'])
@login_required
def upload():
    # Support two file inputs: answer_script (student) and model_answer_file (model solution)
    student_file = request.files.get('answer_script')
    model_file = request.files.get('model_answer_file')
    student_id = request.form.get('student_id')
    subject_id = request.form.get('subject_id')
    present = request.form.get('present') == 'on'

    if not student_file and not model_file:
        flash('No files provided')
        return redirect(url_for('faculty.dashboard'))

    # Ensure at least student & subject chosen when uploading student script
    if student_file and (not student_id or not subject_id):
        flash('Select student and subject for answer script upload')
        return redirect(url_for('faculty.dashboard'))

    # Placeholder mark (created if student script provided)
    placeholder = None
    if student_file:
        if student_file.filename == '':
            flash('No student script selected')
            return redirect(url_for('faculty.dashboard'))
        if allowed_file(student_file.filename):
            filename = secure_filename(student_file.filename)
            upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            student_file.save(upload_path)
            ocr_text = extract_text(upload_path)
            placeholder = Mark.query.filter_by(student_id=student_id, subject_id=subject_id, evaluator_id=current_user.id).first()
            if not placeholder:
                placeholder = Mark(student_id=student_id, subject_id=subject_id, marks_obtained=None, total_marks=None, remarks=None, answer_script=filename, evaluator_id=current_user.id)
                db.session.add(placeholder)
                db.session.flush()
            else:
                placeholder.answer_script = filename
            db.session.add(OCRResult(mark_id=placeholder.id, extracted_text=ocr_text, processed=False, is_model=False, original_filename=filename))
            # Attendance if provided
            if student_id and subject_id:
                db.session.add(Attendance(student_id=student_id, subject_id=subject_id, present=present, timestamp=datetime.now()))
        else:
            flash('Invalid student script file type')
            return redirect(url_for('faculty.dashboard'))

    # Model answer upload not tied to a specific student; needs subject context (choose any student?)
    # Require subject_id for model upload; student_id optional (we can store under a synthetic mark or reuse placeholder if exists)
    if model_file:
        if model_file.filename == '':
            flash('No model answer file selected')
            return redirect(url_for('faculty.dashboard'))
        if not subject_id:
            flash('Select subject for model answer upload')
            return redirect(url_for('faculty.dashboard'))
        if allowed_file(model_file.filename):
            model_filename = secure_filename(model_file.filename)
            model_upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], model_filename)
            model_file.save(model_upload_path)
            model_ocr_text = extract_text(model_upload_path)
            # If no placeholder mark (because maybe only model uploaded now), create synthetic mark with evaluator only
            if not placeholder and student_id and subject_id:
                placeholder = Mark.query.filter_by(student_id=student_id, subject_id=subject_id, evaluator_id=current_user.id).first()
                if not placeholder:
                    placeholder = Mark(student_id=student_id, subject_id=subject_id, evaluator_id=current_user.id)
                    db.session.add(placeholder)
                    db.session.flush()
            if placeholder:
                db.session.add(OCRResult(mark_id=placeholder.id, extracted_text=model_ocr_text, processed=True, is_model=True, original_filename=model_filename))
            else:
                # Create a dummy mark with evaluator only (subject context via subject_id & evaluator) for storing model
                dummy_mark = Mark(student_id=None, subject_id=subject_id, evaluator_id=current_user.id)
                db.session.add(dummy_mark)
                db.session.flush()
                db.session.add(OCRResult(mark_id=dummy_mark.id, extracted_text=model_ocr_text, processed=True, is_model=True, original_filename=model_filename))
        else:
            flash('Invalid model answer file type')
            return redirect(url_for('faculty.dashboard'))

    db.session.commit()
    flash('Upload(s) processed. OCR executed.')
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
    # Removed text model_answer; we now use uploaded model OCR

    if not (student_id and subject_id and total_marks):
        flash('Student, subject and total marks are required')
        return redirect(url_for('faculty.dashboard'))

    mark = Mark.query.filter_by(student_id=student_id, subject_id=subject_id, evaluator_id=current_user.id).first()
    if not mark:
        mark = Mark(student_id=student_id, subject_id=subject_id, evaluator_id=current_user.id)
        db.session.add(mark)
        db.session.flush()

    if answer_script:
        mark.answer_script = answer_script
    elif not mark.answer_script:
        mark.answer_script = None

    # Retrieve latest student OCR and model OCR
    student_ocr = (OCRResult.query
                   .filter_by(mark_id=mark.id, is_model=False)
                   .order_by(OCRResult.id.desc())
                   .first())
    model_ocr = (OCRResult.query
                 .join(Mark, OCRResult.mark_id == Mark.id)
                 .filter(Mark.subject_id == mark.subject_id,
                         Mark.evaluator_id == current_user.id,
                         OCRResult.is_model == True)
                 .order_by(OCRResult.id.desc())
                 .first())
    if not model_ocr:
        # Fallback: any latest model OCR for this subject irrespective of mark linkage
        model_ocr = (OCRResult.query
                     .join(Mark, OCRResult.mark_id == Mark.id)
                     .filter(Mark.subject_id == mark.subject_id,
                             OCRResult.is_model == True)
                     .order_by(OCRResult.id.desc())
                     .first())
    auto_score = None
    # Debug reasons
    if not student_ocr:
        flash('Auto-eval skipped: no student OCR')
    elif not model_ocr:
        flash('Auto-eval skipped: no model OCR')
    elif student_ocr.extracted_text and student_ocr.extracted_text.lower().startswith('ocr error'):
        flash('Auto-eval skipped: OCR error in student script')
    elif model_ocr and model_ocr.extracted_text and model_ocr.extracted_text.lower().startswith('ocr error'):
        flash('Auto-eval skipped: OCR error in model answer OCR')
    elif student_ocr.extracted_text and model_ocr.extracted_text:
        auto_score = evaluate_answer(student_ocr.extracted_text, model_ocr.extracted_text)

    try:
        total = float(total_marks)
    except ValueError:
        flash('Invalid total marks')
        return redirect(url_for('faculty.dashboard'))

    final_marks = None
    if marks_obtained:
        try:
            final_marks = float(marks_obtained)
        except ValueError:
            flash('Invalid marks obtained')
            return redirect(url_for('faculty.dashboard'))
    elif auto_score is not None:
        final_marks = round(auto_score * total, 2)

    mark.total_marks = total
    if final_marks is not None:
        mark.marks_obtained = final_marks

    auto_info = ''
    if auto_score is not None:
        auto_info = f" [Auto-score: {round(auto_score,3)} => {final_marks}/{total}]"
    mark.remarks = (remarks or mark.remarks or '') + auto_info

    db.session.commit()

    notif_text = f"Marks updated for subject ID {subject_id}."
    if auto_score is not None:
        notif_text += f" Auto-score {round(auto_score,3)} applied." if not marks_obtained else f" Auto-score {round(auto_score,3)} recorded."
    notification = Notification(user_id=student_id, message=notif_text)
    db.session.add(notification)
    db.session.commit()

    flash(f'Marks saved. Auto-eval: {round(auto_score,3) if auto_score is not None else "N/A"}')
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
    # Update request status and create notification for student
    req.status = new_status
    notif_msg = f"Re-evaluation {new_status} for mark ID {req.mark_id}."
    if new_status == 'approved' and new_marks:
        notif_msg += f" Marks updated to {new_marks}."
    if new_remarks:
        notif_msg += f" Remarks: {new_remarks}."
    notification = Notification(user_id=req.student_id, message=notif_msg)
    db.session.add(notification)
    db.session.commit()
    flash('Re-evaluation request updated')
    return redirect(url_for('faculty.dashboard'))
