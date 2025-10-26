from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash, generate_password_hash
from app.models import User
from app import db, login_manager
from sqlalchemy import or_  # type: ignore

auth_bp = Blueprint('auth', __name__)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@auth_bp.route('/', methods=['GET', 'POST'])
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form['username']
        password = request.form['password']
        # Allow faculty to login with employee_id or username; for others username
        user = User.query.filter(or_(User.username == identifier, User.employee_id == identifier)).first()
        if user and check_password_hash(user.password_hash, password) and user.is_active:
            login_user(user)
            if user.role == 'student':
                return redirect(url_for('student.dashboard'))
            elif user.role == 'faculty':
                return redirect(url_for('faculty.dashboard'))
            elif user.role == 'hod':
                return redirect(url_for('hod.dashboard'))
        else:
            flash('Invalid credentials or inactive user')
    return render_template('login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']
        name = request.form['name']
        roll_number = request.form.get('roll_number')
        department = request.form.get('department')
        employee_id = request.form.get('employee_id')
        if User.query.filter_by(username=username).first():
            flash('Username already exists')
            return redirect(url_for('auth.register'))
        user = User(
            username=username,
            password_hash=generate_password_hash(password),
            role=role,
            name=name,
            roll_number=roll_number,
            department=department,
            employee_id=employee_id
        )
        db.session.add(user)
        db.session.commit()
        flash('Registration successful. Please login.')
        return redirect(url_for('auth.login'))
    return render_template('register.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))
