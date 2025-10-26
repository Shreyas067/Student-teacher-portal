from flask import Blueprint, render_template, redirect, url_for, request, flash, send_from_directory, current_app
from flask_login import login_required, current_user
from app.models import User, Mark, Notification, ReEvaluationRequest, Subject, Attendance
from app import db
import os

student_bp = Blueprint('student', __name__, url_prefix='/student')

@student_bp.route('/dashboard')
@login_required
def dashboard():
    # Fetch marks, notifications
    marks = Mark.query.filter_by(student_id=current_user.id).all()
    notifications = Notification.query.filter_by(user_id=current_user.id).all()
    subjects = Subject.query.all()
    # Attendance aggregation per subject
    attendance_records = Attendance.query.filter_by(student_id=current_user.id).all()
    summary_map = {}
    for rec in attendance_records:
        sub_id = rec.subject_id
        if sub_id not in summary_map:
            summary_map[sub_id] = {'present': 0, 'total': 0}
        summary_map[sub_id]['total'] += 1
        if rec.present:
            summary_map[sub_id]['present'] += 1
    attendance_summary = []
    for sub_id, data in summary_map.items():
        subject = next((s for s in subjects if s.id == sub_id), None)
        percentage = round((data['present'] / data['total']) * 100, 2) if data['total'] > 0 else 0
        attendance_summary.append({
            'subject_name': subject.name if subject else sub_id,
            'present': data['present'],
            'total': data['total'],
            'percentage': percentage
        })
    # Overall present count (optional)
    attendance_count = sum(d['present'] for d in summary_map.values())
    return render_template('student_dashboard.html', user=current_user, marks=marks, notifications=notifications, subjects=subjects, attendance_summary=attendance_summary, attendance_count=attendance_count)

@student_bp.route('/download/<filename>')
@login_required
def download_script(filename):
    upload_folder = os.path.join(current_app.root_path, 'static', 'uploads')
    try:
        return send_from_directory(upload_folder, filename, as_attachment=True)
    except FileNotFoundError:
        flash('File not found.')
        return redirect(url_for('student.dashboard'))

@student_bp.route('/download/mark/<int:mark_id>')
@login_required
def download_script_mark(mark_id):
    mark = Mark.query.get_or_404(mark_id)
    # Ensure the current student owns this mark
    if mark.student_id != current_user.id:
        flash('Unauthorized access to file.')
        return redirect(url_for('student.dashboard'))
    filename = mark.answer_script
    if not filename:
        flash('No file associated with this record.')
        return redirect(url_for('student.dashboard'))
    upload_folder = current_app.config['UPLOAD_FOLDER']
    file_path = os.path.join(upload_folder, filename)
    if not os.path.exists(file_path):
        flash('File not found on server.')
        return redirect(url_for('student.dashboard'))
    return send_from_directory(upload_folder, filename, as_attachment=True)

@student_bp.route('/re_evaluate/<int:mark_id>', methods=['POST'])
@login_required
def re_evaluate(mark_id):
    reason = request.form.get('reason')
    req = ReEvaluationRequest(mark_id=mark_id, student_id=current_user.id, reason=reason)
    db.session.add(req)
    db.session.commit()
    flash('Re-evaluation request submitted.')
    return redirect(url_for('student.dashboard'))
