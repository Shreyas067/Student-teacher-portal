from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from app.models import User, Mark, Subject, Attendance, ReEvaluationRequest, OCRResult
from app import db

hod_bp = Blueprint('hod', __name__, url_prefix='/hod')

@hod_bp.route('/dashboard')
@login_required
def dashboard():
    students = User.query.filter_by(role='student').all()
    faculty = User.query.filter_by(role='faculty').all()
    subjects = Subject.query.all()
    marks = Mark.query.all()
    attendance = Attendance.query.all()
    subject_averages = {}
    for subject in subjects:
        subject_marks = [m.marks_obtained for m in marks if m.subject_id == subject.id]
        avg = sum(subject_marks) / len(subject_marks) if subject_marks else 0
        subject_averages[subject.name] = avg
    return render_template('hod_dashboard.html', user=current_user, students=students, faculty=faculty, subjects=subjects, marks=marks, attendance=attendance, subject_averages=subject_averages)

@hod_bp.route('/toggle_user/<int:user_id>')
@login_required
def toggle_user(user_id):
    user = User.query.get(user_id)
    if user:
        user.is_active = not user.is_active
        db.session.commit()
        flash('User status updated.')
    return redirect(url_for('hod.dashboard'))

@hod_bp.route('/create_subject', methods=['POST'])
@login_required
def create_subject():
    name = request.form.get('name')
    code = request.form.get('code')
    if name and code and not Subject.query.filter_by(code=code).first():
        db.session.add(Subject(name=name, code=code))
        db.session.commit()
        flash('Subject created')
    else:
        flash('Invalid subject or code exists')
    return redirect(url_for('hod.dashboard'))

@hod_bp.route('/update_subject/<int:subject_id>', methods=['POST'])
@login_required
def update_subject(subject_id):
    subject = Subject.query.get(subject_id)
    if subject:
        subject.name = request.form.get('name') or subject.name
        subject.code = request.form.get('code') or subject.code
        db.session.commit()
        flash('Subject updated')
    return redirect(url_for('hod.dashboard'))

@hod_bp.route('/create_user', methods=['POST'])
@login_required
def create_user():
    username = request.form.get('username')
    role = request.form.get('role')  # student or faculty
    name = request.form.get('name')
    roll_number = request.form.get('roll_number')
    department = request.form.get('department')
    from werkzeug.security import generate_password_hash  # type: ignore
    password = request.form.get('password') or 'password123'
    if username and role in ['student','faculty'] and not User.query.filter_by(username=username).first():
        user = User(username=username, password_hash=generate_password_hash(password), role=role, name=name, roll_number=roll_number, department=department)
        db.session.add(user)
        db.session.commit()
        flash('User created')
    else:
        flash('Invalid or duplicate user')
    return redirect(url_for('hod.dashboard'))

@hod_bp.route('/bulk_delete', methods=['POST'])
@login_required
def bulk_delete():
    entity = request.form.get('entity')
    ids = request.form.getlist('ids')
    if not ids:
        flash('No items selected')
        return redirect(url_for('hod.dashboard'))
    try:
        ids_int = [int(i) for i in ids]
    except ValueError:
        flash('Invalid IDs')
        return redirect(url_for('hod.dashboard'))
    deleted = 0
    if entity == 'users':
        # Avoid deleting HOD accounts
        for u in User.query.filter(User.id.in_(ids_int)).all():
            if u.role != 'hod':
                db.session.delete(u)
                deleted += 1
    elif entity == 'subjects':
        for s in Subject.query.filter(Subject.id.in_(ids_int)).all():
            db.session.delete(s)
            deleted += 1
    elif entity == 'marks':
        for m in Mark.query.filter(Mark.id.in_(ids_int)).all():
            ReEvaluationRequest.query.filter_by(mark_id=m.id).delete(synchronize_session=False)
            OCRResult.query.filter_by(mark_id=m.id).delete(synchronize_session=False)
            db.session.delete(m)
            deleted += 1
    elif entity == 'attendance':
        for a in Attendance.query.filter(Attendance.id.in_(ids_int)).all():
            db.session.delete(a)
            deleted += 1
    else:
        flash('Unknown entity')
        return redirect(url_for('hod.dashboard'))
    db.session.commit()
    flash(f'Deleted {deleted} {entity} records')
    return redirect(url_for('hod.dashboard'))
