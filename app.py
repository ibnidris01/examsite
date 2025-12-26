from flask import Flask, render_template, redirect, url_for, request, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from functools import wraps
import random

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///exam_app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    department = db.Column(db.String(50))
    subject = db.Column(db.String(100))
    question = db.Column(db.String(255))
    option_a = db.Column(db.String(100))
    option_b = db.Column(db.String(100))
    option_c = db.Column(db.String(100))
    option_d = db.Column(db.String(100))
    correct_answer = db.Column(db.String(1))

class ExamResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    department = db.Column(db.String(50))
    subject = db.Column(db.String(100))
    score = db.Column(db.Float)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

ADMIN_EMAIL = "admin@school.com"
ADMIN_PASSWORD = "admin123"

with app.app_context():
    db.create_all()
    admin = User.query.filter_by(email=ADMIN_EMAIL).first()
    if not admin:
        new_admin = User(
            name="Administrator",
            email=ADMIN_EMAIL,
            password_hash=generate_password_hash(ADMIN_PASSWORD),
            is_admin=True
        )
        db.session.add(new_admin)
        db.session.commit()

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash("Admin access required.", "danger")
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper

def get_subjects_by_department(department):
    subjects = {
        "Science": ["English Language", "Mathematics", "Biology", "Chemistry", "Physics",
                    "Agricultural Science", "Geography", "Further Mathematics", "Computer Studies",
                    "Technical Drawing", "Civic Education", "Economics (optional)"],
        "Commercial": ["English Language", "Mathematics", "Economics", "Commerce", "Financial Accounting",
                       "Business Studies-Office Practice", "Marketing", "Geography (optional)",
                       "Civic Education", "Computer Studies"],
        "Art": ["English Language", "Mathematics", "Literature in English", "Government",
                "Christian Religious Studies", "Islamic Religious Studies", "History",
                "Fine Art-Visual Art", "Music-Theatre Arts (optional)",
                "Civic Education", "Economics (optional)", "Geography (optional)"]
    }
    return subjects.get(department, [])

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']

        if User.query.filter_by(email=email).first():
            flash('Email already registered.')
            return redirect(url_for('register'))

        user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password)
        )
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! You can now log in.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            if user.is_admin:
                return redirect(url_for('admin_select_department'))
            return redirect(url_for('select_department'))
        else:
            flash('Invalid email or password')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.')
    return redirect(url_for('login'))

# Admin routes
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form.get("email").strip().lower()
        password = request.form.get("password")
        admin = User.query.filter_by(email=email, is_admin=True).first()
        if admin and check_password_hash(admin.password_hash, password):
            login_user(admin)
            flash("Admin login successful.", "success")
            return redirect(url_for("admin_select_department"))
        else:
            flash("Invalid credentials.", "danger")
    return render_template("admin_login.html")

@app.route("/admin/select_department", methods=["GET", "POST"])
@login_required
@admin_required
def admin_select_department():
    departments = ["Science", "Commercial", "Art"]
    if request.method == "POST":
        department = request.form.get("department")
        session["admin_department"] = department
        return redirect(url_for("admin_select_subject", department=department))
    return render_template("select_department.html", departments=departments, user_type="admin")

@app.route("/admin/select_subject/<department>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_select_subject(department):
    subjects = get_subjects_by_department(department)
    if request.method == "POST":
        return redirect(url_for("admin_dashboard", department=department, subject=request.form.get("subject")))
    return render_template("select_subject.html", department=department, subjects=subjects, user_type="admin")

@app.route("/admin/dashboard/<department>/<subject>")
@login_required
@admin_required
def admin_dashboard(department, subject):
    questions = Question.query.filter_by(department=department, subject=subject).all()
    return render_template("admin_dashboard.html", department=department, subject=subject, questions=questions)

@app.route("/admin/add_question/<department>/<subject>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_add_question(department, subject):
    if request.method == "POST":
        q = Question(
            department=department,
            subject=subject,
            question=request.form.get("question"),
            option_a=request.form.get("option_a"),
            option_b=request.form.get("option_b"),
            option_c=request.form.get("option_c"),
            option_d=request.form.get("option_d"),
            correct_answer=request.form.get("correct_answer").upper()
        )
        db.session.add(q)
        db.session.commit()
        flash("Question added", "success")
        return redirect(url_for("admin_dashboard", department=department, subject=subject))
    return render_template("add_question.html", department=department, subject=subject)

@app.route("/admin/edit_question/<int:qid>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_edit_question(qid):
    q = Question.query.get_or_404(qid)
    if request.method == "POST":
        q.question = request.form.get("question")
        q.option_a = request.form.get("option_a")
        q.option_b = request.form.get("option_b")
        q.option_c = request.form.get("option_c")
        q.option_d = request.form.get("option_d")
        q.correct_answer = request.form.get("correct_answer").upper()
        db.session.commit()
        flash("Question updated", "success")
        return redirect(url_for("admin_dashboard", department=q.department, subject=q.subject))
    return render_template("edit_question.html", q=q)

@app.route("/admin/delete_question/<int:qid>", methods=["POST"])
@login_required
@admin_required
def admin_delete_question(qid):
    q = Question.query.get_or_404(qid)
    dept, subj = q.department, q.subject
    db.session.delete(q)
    db.session.commit()
    flash("Deleted", "info")
    return redirect(url_for("admin_dashboard", department=dept, subject=subj))

# Student routes
@app.route("/select_department", methods=["GET", "POST"])
@login_required
def select_department():
    departments = ["Science", "Commercial", "Art"]
    if request.method == "POST":
        session["department"] = request.form.get("department")
        return redirect(url_for("select_subject", department=session["department"]))
    return render_template("select_department.html", departments=departments, user_type="student")

@app.route("/select_subject/<department>", methods=["GET", "POST"])
@login_required
def select_subject(department):
    subjects = get_subjects_by_department(department)
    if request.method == "POST":
        return redirect(url_for("start_exam", department=department, subject=request.form.get("subject")))
    return render_template("select_subject.html", department=department, subjects=subjects, user_type="student")

@app.route("/start_exam/<department>/<subject>", methods=["GET", "POST"])
@login_required
def start_exam(department, subject):
    questions = Question.query.filter_by(department=department, subject=subject).all()
    if not questions:
        flash("No questions for this subject", "warning")
        return redirect(url_for("select_department"))
    selected = random.sample(questions, min(10, len(questions)))
    session["exam_qids"] = [q.id for q in selected]
    session["exam_department"] = department
    session["exam_subject"] = subject
    return render_template("exam.html", questions=selected, subject=subject, department=department)

@app.route("/submit_exam", methods=["POST"])
@login_required
def submit_exam():
    qids = session.get("exam_qids", [])
    department = session.get("exam_department")
    subject = session.get("exam_subject")
    if not qids:
        flash("No exam session found", "danger")
        return redirect(url_for("select_department"))
    correct_count = 0
    for qid in qids:
        chosen = request.form.get(str(qid))
        q = Question.query.get(qid)
        if q and q.correct_answer == (chosen or ""):
            correct_count += 1
    total = len(qids)
    score = round((correct_count / total) * 100, 2)
    result = ExamResult(user_id=current_user.id, department=department, subject=subject, score=score)
    db.session.add(result)
    db.session.commit()
    session.pop("exam_qids", None)
    session.pop("exam_department", None)
    session.pop("exam_subject", None)
    return render_template("result.html", score=score, correct=correct_count, total=total, subject=subject, department=department)

@app.route("/history")
@login_required
def history():
    results = ExamResult.query.filter_by(user_id=current_user.id).all()
    return render_template("history.html", results=results)

if __name__ == "__main__":
    app.run(debug=True)
