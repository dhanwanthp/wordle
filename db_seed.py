from models import db, User, Word
from app import app
from werkzeug.security import generate_password_hash


def seed_words():
    """Add starter words to the database"""
    words = [
        "APPLE", "BREAD", "CLOUD", "DREAM", "EAGLE",
        "FRAME", "GHOST", "HONEY", "IMAGE", "JOKER",
        "KNIFE", "LIGHT", "MONEY", "NURSE", "OCEAN",
        "PILOT", "QUEEN", "RIVER", "SMILE", "TRUST"
    ]

    for word_text in words:
        if not Word.query.filter_by(word=word_text).first():
            word = Word(word=word_text)
            db.session.add(word)

    db.session.commit()
    print(f"Seeded {len(words)} words")


def create_admin():
    # Create admin user
    username = "admin"
    password = "Admin@123"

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
        print("Admin user already exists.")


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_words()
        create_admin()
        print("Database setup complete!")