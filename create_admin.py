from models import db, User
from app import app
from werkzeug.security import generate_password_hash

username = "admin"
password = "Admin@123"

with app.app_context():
    if not User.query.filter_by(username=username).first():
        admin = User(
            username=username,
            password_hash=generate_password_hash(password),
            role="admin"
        )
        db.session.add(admin)
        db.session.commit()
        print("Admin user created.")
    else:
        print("Admin already exists.")
