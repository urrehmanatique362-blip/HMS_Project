from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'academic_project_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
# MAPPING: Which user owns which module?
MODULE_OWNERS = {
    'patients': 'ahmar',
    'doctors': 'dawood',
    'appointments': 'rayyan',
    'lab': 'ahtisham'
}

# ===========================
# DATABASE MODELS
# ===========================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False)

class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(10), nullable=False)
    contact = db.Column(db.String(20), nullable=False)
    history = db.Column(db.Text)
    reg_date = db.Column(db.DateTime, default=datetime.utcnow)

class Doctor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    specialization = db.Column(db.String(100), nullable=False)
    schedule = db.Column(db.String(100))
    contact = db.Column(db.String(20))

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'))
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'))
    date = db.Column(db.String(20), nullable=False)
    time = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default='Scheduled')
    patient = db.relationship('Patient', backref='appointments')
    doctor = db.relationship('Doctor', backref='appointments')

class LabReport(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'))
    test_name = db.Column(db.String(100), nullable=False)
    result = db.Column(db.Text, nullable=False)
    report_date = db.Column(db.DateTime, default=datetime.utcnow)
    patient = db.relationship('Patient', backref='reports')

# ===========================
# ROUTES
# ===========================

@app.route('/')
def home():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    # If already logged in, go to dashboard
    if 'user_id' in session:
        return redirect(url_for('home'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        # Check password hash
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            return redirect(url_for('home'))
        else:
            flash('Invalid Username or Password', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# --- Module Routes ---
@app.route('/authorize/<module_name>', methods=['GET', 'POST'])
def authorize_module(module_name):
    # If main user is not logged in, kick them out
    if 'user_id' not in session:
        return redirect(url_for('login'))

    target_owner = MODULE_OWNERS.get(module_name)

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Verify credentials against DB
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            # Check if this is the CORRECT user for this module
            if user.username == target_owner or user.username == 'admin': # Admin can open anything
                # GRANT ACCESS using a specific session key
                session[f'access_{module_name}'] = True
                flash(f'Access Granted to {module_name.upper()} Module', 'success')
                return redirect(url_for(module_name))
            else:
                flash(f'Access Denied! You must log in as {target_owner}', 'danger')
        else:
            flash('Invalid Password', 'danger')

    return render_template('module_login.html', module_name=module_name, required_user=target_owner)


@app.route('/patients', methods=['GET', 'POST'])
@app.route('/patients', methods=['GET', 'POST'])
def patients():
    # 1. Main Login Check
    if 'user_id' not in session: return redirect(url_for('login'))
    
    # 2. Module Specific Lock Check (NEW)
    if not session.get('access_patients'):
        return redirect(url_for('authorize_module', module_name='patients'))
    
    # ... (Rest of your existing Patient code remains here) ...
    search_query = request.args.get('search')
    if search_query:
        all_patients = Patient.query.filter((Patient.name.contains(search_query)) | (Patient.contact.contains(search_query))).all()
    else:
        all_patients = Patient.query.all()
        
    if request.method == 'POST':
        new_p = Patient(name=request.form['name'], age=request.form['age'], gender=request.form['gender'], contact=request.form['contact'], history=request.form['history'])
        db.session.add(new_p)
        db.session.commit()
        return redirect(url_for('patients'))
    return render_template('patients.html', patients=all_patients)

@app.route('/patient/delete/<int:id>')
def delete_patient(id):
    Patient.query.filter_by(id=id).delete()
    db.session.commit()
    return redirect(url_for('patients'))

@app.route('/doctors', methods=['GET', 'POST'])
@app.route('/doctors', methods=['GET', 'POST'])
def doctors():
    if 'user_id' not in session: return redirect(url_for('login'))

    # 2. Module Lock Check (NEW)
    if not session.get('access_doctors'):
        return redirect(url_for('authorize_module', module_name='doctors'))

    # ... (Rest of existing code) ...
    search_query = request.args.get('search')
    if search_query:
        all_docs = Doctor.query.filter((Doctor.name.contains(search_query)) | (Doctor.specialization.contains(search_query))).all()
    else:
        all_docs = Doctor.query.all()

    if request.method == 'POST':
        new_d = Doctor(name=request.form['name'], specialization=request.form['specialization'], schedule=request.form['schedule'], contact=request.form['contact'])
        db.session.add(new_d)
        db.session.commit()
        return redirect(url_for('doctors'))
    return render_template('doctors.html', doctors=all_docs)

@app.route('/doctor/delete/<int:id>')
def delete_doctor(id):
    Doctor.query.filter_by(id=id).delete()
    db.session.commit()
    return redirect(url_for('doctors'))

@app.route('/appointments', methods=['GET', 'POST'])
@app.route('/appointments', methods=['GET', 'POST'])
def appointments():
    if 'user_id' not in session: return redirect(url_for('login'))

    # 2. Module Lock Check (NEW)
    if not session.get('access_appointments'):
        return redirect(url_for('authorize_module', module_name='appointments'))

    # ... (Rest of existing code) ...
    appointments = Appointment.query.all()
    patients = Patient.query.all()
    doctors = Doctor.query.all()

    if request.method == 'POST':
        new_app = Appointment(patient_id=request.form['patient_id'], doctor_id=request.form['doctor_id'], date=request.form['date'], time=request.form['time'])
        db.session.add(new_app)
        db.session.commit()
        return redirect(url_for('appointments'))
    return render_template('appointments.html', appointments=appointments, patients=patients, doctors=doctors)
@app.route('/appointment/delete/<int:id>')
def delete_appointment(id):
    Appointment.query.filter_by(id=id).delete()
    db.session.commit()
    return redirect(url_for('appointments'))

@app.route('/lab', methods=['GET', 'POST'])
@app.route('/lab', methods=['GET', 'POST'])
def lab():
    if 'user_id' not in session: return redirect(url_for('login'))

    # 2. Module Lock Check (NEW)
    if not session.get('access_lab'):
        return redirect(url_for('authorize_module', module_name='lab'))

    # ... (Rest of existing code) ...
    reports = LabReport.query.all()
    patients = Patient.query.all()
    if request.method == 'POST':
        new_report = LabReport(patient_id=request.form['patient_id'], test_name=request.form['test_name'], result=request.form['result'])
        db.session.add(new_report)
        db.session.commit()
        return redirect(url_for('lab'))
    return render_template('lab.html', reports=reports, patients=patients)

@app.route('/lab/delete/<int:id>')
def delete_lab(id):
    LabReport.query.filter_by(id=id).delete()
    db.session.commit()
    return redirect(url_for('lab'))

# ===========================
# APP CONTEXT & SETUP
# ===========================
with app.app_context():
    db.create_all()
    
    # Create Users if they don't exist
    users = [
        ('admin', 'admin123', 'Admin'),
        ('ahmar', 'ahmar123', 'Receptionist'),
        ('dawood', 'dawood123', 'Doctor'),
        ('rayyan', 'rayyan123', 'Staff'),
        ('ahtisham', 'lab123', 'LabTech')
    ]
    
    for u, p, r in users:
        if not User.query.filter_by(username=u).first():
            hashed = generate_password_hash(p)
            db.session.add(User(username=u, password=hashed, role=r))
            print(f"Creating user: {u}")
    
    db.session.commit()

if __name__ == '__main__':
    app.run(debug=True)