# Exam Evaluation System - Folder Structure

- app/
  - __init__.py
  - models.py
  - routes/
    - auth.py
    - student.py
    - faculty.py
    - hod.py
  - templates/
    - login.html
    - student_dashboard.html
    - faculty_dashboard.html
    - hod_dashboard.html
  - static/
    - uploads/  # for uploaded answer scripts and evaluation files
    - css/
    - js/
- config.py
- requirements.txt
- run.py
- README.md
- .github/
  - copilot-instructions.md

# Description
- `app/` contains all Flask app code (models, routes, static files, templates)
- `migrations/` for Alembic/Flask-Migrate
- `config.py` for configuration (DB, secret keys, etc.)
- `requirements.txt` for dependencies
- `run.py` to start the Flask app
