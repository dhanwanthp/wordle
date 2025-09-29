from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Word, Score, Guess
from dotenv import load_dotenv
import os
import re
from functools import wraps
from datetime import datetime, date
from sqlalchemy import func, case
from datetime import timezone, timedelta

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///wordle.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "admin":
            flash("You must be an admin to access this page.", "danger")
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)

    return decorated_function

# User registration
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()

        if len(username) < 5 or not re.match(r'^[A-Za-z]+$', username):
            flash('Username must have at least 5 letters.')
            return redirect(url_for('register'))

        if len(password) < 5 or not re.search(r'[A-Za-z]', password) or \
                not re.search(r'\d', password) or not re.search(r'[$%@*]', password):
            flash('Password must have 5+ chars, include letter, digit, and one of $,%,*,@')
            return redirect(url_for('register'))

        if User.query.filter_by(username=username).first():
            flash('Username already exists.')
            return redirect(url_for('register'))

        hash_pw = generate_password_hash(password)
        new_user = User(username=username, password_hash=hash_pw, role='player')
        db.session.add(new_user)
        db.session.commit()

        flash('Registered successfully. Please login.')
        return redirect(url_for('login'))
    return render_template('register.html')


# Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username).first()
        if user is None:
            flash("User not found", "danger")
            return render_template('login.html')

        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            if user.role == "admin":
                return redirect(url_for('admin_report'))
            else:
                return redirect(url_for('dashboard'))

        flash("Invalid credentials", "danger")

    return render_template('login.html')


# Logout
@app.route('/logout', methods=['GET', 'POST'])
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


# User Dashboard
@app.route('/')
@login_required
def home():
    return redirect(url_for('dashboard'))

IST_OFFSET = timedelta(hours=5, minutes=30)

def to_ist(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc).astimezone(timezone(IST_OFFSET))

@app.route('/dashboard')
@login_required
def dashboard():
    scores = Score.query.filter_by(user_id=current_user.id).order_by(Score.played_at.desc()).all()
    for s in scores:
        s.played_at = to_ist(s.played_at)
    return render_template('dashboard.html', scores=scores)


# Game Logic
@app.route('/play', methods=['GET', 'POST'])
@login_required
def play():
    today = date.today()
    games_today = Score.query.filter(
        Score.user_id == current_user.id,
        func.date(Score.played_at) == today
    ).count()

    if games_today >= 3:
        return render_template('play.html', message="You have reached your 3 games limit for today.")

    if 'target_word' not in session:
        word_obj = Word.query.order_by(func.random()).first()
        if not word_obj:
            flash("No words available. Please contact admin.")
            return redirect(url_for('dashboard'))
        session['target_word'] = word_obj.word
        session['attempts'] = []

    if request.method == 'POST':
        guess = request.form['guess'].strip().upper()

        if len(guess) != 5:
            return render_template('play.html', attempts=session['attempts'], error="Word must be 5 letters")

        target = session['target_word']
        result = []

        print(len(session['attempts']))
        print(session['attempts'])
        if len(session['attempts']) == 5:
            score = Score(
                user_id=current_user.id,
                word=target,
                attempts=5,
                result='LOSS'
            )
            db.session.add(score)
            db.session.commit()

            # Clear session
            session.pop('target_word', None)
            session.pop('attempts', None)

            return render_template('play.html', message=f"Better luck next time! The word was {target}")

        for i, ch in enumerate(guess):
            if ch == target[i]:
                result.append(('green', ch))
            elif ch in target:
                result.append(('orange', ch))
            else:
                result.append(('grey', ch))

        attempts = session.get('attempts', [])
        attempts.append(result)
        session['attempts'] = attempts
        session.modified = True

        guess_record = Guess(
            user_id=current_user.id,
            word=target,
            guess=guess,
            correct=(guess == target)
        )
        db.session.add(guess_record)
        db.session.commit()

        if guess == target:
            score = Score(
                user_id=current_user.id,
                word=target,
                attempts=len(session['attempts']),
                result='WIN'
            )
            db.session.add(score)
            db.session.commit()
            session.pop('target_word', None)
            session.pop('attempts', None)

            return render_template('play.html', message="You won!")


    return render_template('play.html', attempts=session.get('attempts', []))


@app.route('/giveup', methods=['POST'])
@login_required
def giveup():
    word = session.get('target_word')
    if word:
        score = Score(
            user_id=current_user.id,
            word=word,
            attempts=0,
            result='LOSS'
        )
        db.session.add(score)
        db.session.commit()

    session.pop('target_word', None)
    session.pop('attempts', None)

    return redirect(url_for('dashboard'))


#  Admin Reports
@app.route('/admin/report', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_report():
    daily_report = None
    user_report = None
    report_date = None
    report_user = None

    if request.method == 'POST':
        report_type = request.form['report_type']

        if report_type == 'daily':
            report_date = request.form['report_date']
            report_date_obj = datetime.strptime(report_date, '%Y-%m-%d').date()

            num_users = db.session.query(func.count(func.distinct(Score.user_id))).filter(
                func.date(Score.played_at) == report_date_obj
            ).scalar()

            correct_guesses = Score.query.filter(
                func.date(Score.played_at) == report_date_obj,
                Score.result == 'WIN'
            ).count()

            daily_report = {
                "num_users": num_users or 0,
                "correct_guesses": correct_guesses
            }

        elif report_type == 'user':
            report_user = request.form['report_user']
            user = User.query.filter_by(username=report_user).first()
            if user:
                user_stats = db.session.query(
                    func.date(Score.played_at).label('date'),
                    func.count(Score.id).label('words_tried'),
                    func.sum(case((Score.result == 'WIN', 1), else_=0)).label('correct_guesses')
                ).filter(Score.user_id == user.id).group_by(func.date(Score.played_at)).all()

                user_report = [
                    {
                        "date": stat.date,
                        "words_tried": stat.words_tried,
                        "correct_guesses": stat.correct_guesses or 0
                    }
                    for stat in user_stats
                ]

    return render_template(
        'admin_reports.html',
        daily_report=daily_report,
        report_date=report_date,
        user_report=user_report,
        report_user=report_user
    )


@app.route('/admin/report/day/<date>')
@login_required
@admin_required
def report_day(date):
    try:
        report_date_obj = datetime.strptime(date, '%Y-%m-%d').date()
        user_count = db.session.query(func.count(func.distinct(Guess.user_id))).filter(
            func.date(Guess.timestamp) == report_date_obj
        ).scalar()
        correct_count = Guess.query.filter(
            func.date(Guess.timestamp) == report_date_obj,
            Guess.correct == True
        ).count()

        return render_template('report_day.html',
                               date=date,
                               user_count=user_count or 0,
                               correct_count=correct_count)
    except ValueError:
        return "Invalid date format", 400


@app.route('/admin/report/user/<username>')
@login_required
@admin_required
def report_user(username):
    user = User.query.filter_by(username=username).first()
    if not user:
        return f"No user found with username {username}", 404
    user_stats = db.session.query(
        func.date(Guess.timestamp).label('date'),
        func.count(Guess.id).label('total_attempts'),
        func.sum(func.case([(Guess.correct == True, 1)], else_=0)).label('correct_attempts')
    ).filter(Guess.user_id == user.id).group_by(func.date(Guess.timestamp)).order_by('date').all()

    report = [(stat.date, stat.total_attempts, stat.correct_attempts or 0) for stat in user_stats]

    return render_template('report_user.html', username=username, report=report)


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)