# Exam Evaluation System

A web-based exam evaluation system with role-based login (Student, Faculty, HOD), file uploads, marks management, analytics, and GCP deployment.

## Tech Stack
- Python (Flask for backend and frontend)
- PostgreSQL
- GCP (Cloud SQL, Cloud Storage)

## Features
- Role-based authentication (Student, Faculty, HOD)
- Upload/download answer scripts
- Marks entry and analytics (graphs)
- Notifications and re-evaluation requests
- Admin controls for HOD

## Local Development
1. Set up Python environment (venv or conda)
2. Install dependencies: `pip install -r requirements.txt`
3. Set up PostgreSQL and update `config.py`
4. Run the app: `python run.py`

## GCP Deployment
- Prepare Dockerfile and app.yaml for App Engine or Cloud Run
- Use GCP Cloud SQL and Cloud Storage

---

This project is under active development. See `copilot-instructions.md` for workspace-specific guidance.
