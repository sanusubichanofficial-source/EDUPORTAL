import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from datetime import datetime
from collections import defaultdict


app = Flask(__name__)
app.secret_key = 'edu_portal_final_2026'

# --- DATABASE CONFIG ---
basedir = os.path.abspath(os.path.dirname(__file__))

# CHANGE THIS LINE specifically:
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'users.db')

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- MODELS (Restored with College ID) ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    college_id = db.Column(db.String(50), unique=True, nullable=True) # ID for Students
    role = db.Column(db.String(20), default='student') # 'student' or 'teacher'

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    subject = db.Column(db.String(100))
    teacher = db.Column(db.String(100))
    status = db.Column(db.String(20))
    date = db.Column(db.String(20))

class Assignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    subject = db.Column(db.String(100))
    deadline = db.Column(db.String(50))
    file_name = db.Column(db.String(200))
    posted_date = db.Column(db.String(20)) # Added this column

with app.app_context():
    db.create_all()

# --- DASHBOARD LOGIC ---
@app.route('/')
def dashboard():
    if 'username' not in session: 
        return redirect(url_for('login'))
    return render_template('dashboard.html')

# --- LOGIN (Saves Role & ID to Session) ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form.get('username'), 
                                   password=request.form.get('password')).first()
        if user:
            session['username'] = user.username
            session['user_id'] = user.id
            session['role'] = user.role
            return redirect(url_for('dashboard'))
        flash("Invalid Credentials")
    return render_template('login.html')

# --- REGISTER (Handles Teacher/Student roles) ---
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        new_user = User(
            username=request.form.get('username'),
            password=request.form.get('password'),
            college_id=request.form.get('college_id'),
            role=request.form.get('role')
        )
        try:
            db.session.add(new_user)
            db.session.commit()
            return redirect(url_for('login'))
        except Exception:
            db.session.rollback()
            return "Error: Username or College ID already exists!"
    return render_template('register.html')

# --- ATTENDANCE MARKING ---
@app.route('/attendance', methods=['GET', 'POST'])
def attendance_marking():
    if 'username' not in session: 
        return redirect(url_for('login'))
    
    # --- PASTE THIS NEW BLOCK HERE ---
    if session.get('role') == 'teacher':
        # This kicks the teacher back to the dashboard if they try to access this page
        return redirect(url_for('dashboard'))
    # ---------------------------------

    if request.method == 'POST':
        subjects = request.form.getlist('subject[]')
        teachers = request.form.getlist('teacher[]')
        statuses = request.form.getlist('status[]')
        date = request.form.get('date')
        for i in range(len(subjects)):
            new_rec = Attendance(user_id=session['user_id'], subject=subjects[i], 
                                teacher=teachers[i], status=statuses[i], date=date)
            db.session.add(new_rec)
        db.session.commit()
        return redirect(url_for('attendance_history'))
        
    return render_template('add_attendance.html')

# --- ATTENDANCE HISTORY (Grouped by Date) ---
@app.route('/view_attendance')
def attendance_history():
    if 'username' not in session: 
        return redirect(url_for('login'))
    
    search_id = request.args.get('student_id')
    grouped_data = defaultdict(list)

    if session.get('role') == 'teacher':
        if search_id:
            # ONLY if search_id is provided, fetch those specific records
            records = Attendance.query.join(User).filter(User.college_id == search_id).all()
            for r in records:
                grouped_data[r.date].append(r)
        else:
            # If no search_id, records stay empty!
            records = []
    else:
        # Students still see their own automatically
        records = Attendance.query.filter_by(user_id=session['user_id']).all()
        for r in records:
            grouped_data[r.date].append(r)

    return render_template('view_student_attendance.html', grouped_data=grouped_data, search_id=search_id)

# --- ASSIGNMENT VIEW ---
@app.route('/assignments')
def assignments():
    if 'username' not in session: return redirect(url_for('login'))
    all_asgn = Assignment.query.all()
    return render_template('assignments.html', assignments=all_asgn)

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True) # Creates the folder if missing

@app.route('/add_assignment', methods=['GET', 'POST'])
def add_assignment():
    if 'role' not in session or session['role'] != 'teacher':
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        # Get the single date for the whole batch from the top of the form
        p_date = request.form.get('posted_date')

        titles = request.form.getlist('title[]')
        subjects = request.form.getlist('subject[]')
        deadlines = request.form.getlist('deadline[]')
        files = request.files.getlist('file[]')

        for i in range(len(titles)):
            # 1. Handle the file for this specific row
            filename = None
            if i < len(files) and files[i].filename != '':
                file = files[i]
                filename = secure_filename(file.filename)
                # Save file to static/uploads folder
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

            # 2. Create the Assignment object with the filename defined
            new_asgn = Assignment(
                title=titles[i],
                subject=subjects[i],
                deadline=deadlines[i],
                file_name=filename, # Now this is defined above
                posted_date=p_date
            )
            db.session.add(new_asgn)

        db.session.commit()
        return redirect(url_for('assignments'))

    return render_template('add_assignment.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)