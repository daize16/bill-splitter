from app import app, db
from models import User, Bill, Debtor
from werkzeug.security import generate_password_hash

with app.app_context():

    # Drop & create tables (optional, for testing only)
    db.drop_all()
    db.create_all()

    # Create superuser
    superuser = User(
        name="Admin",
        email="admin@example.com",
        password_hash=generate_password_hash("SuperSecure123", method="pbkdf2:sha256"),
        is_admin=True
    )

    # Regular users
    user1 = User(
        name="Dwaraka",
        email="dwaraka@example.com",
        password_hash=generate_password_hash("dwarakapass", method="pbkdf2:sha256")
    )

    user2 = User(
        name="Megan",
        email="megan@example.com",
        password_hash=generate_password_hash("meganpass", method="pbkdf2:sha256")
    )

    user3 = User(
        name="Demi",
        email="demi@example.com",
        password_hash=generate_password_hash("demipass", method="pbkdf2:sha256")
    )

    user4 = User(
        name="Gustav",
        email="gustav@example.com",
        password_hash=generate_password_hash("gustavpass", method="pbkdf2:sha256")
    )

    db.session.add_all([superuser, user1, user2, user3, user4])
    db.session.commit()

    print("Database populated with users, superuser, bills, and debtors.")