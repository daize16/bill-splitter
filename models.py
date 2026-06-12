from datetime import datetime
from decimal import Decimal
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import relationship
import enum

db = SQLAlchemy()



# ENUMERATIONS
class BillStatus(enum.Enum):
    """Status of a bill."""
    pending = "pending"
    paid = "paid"
    archived = "archived"


class DebtorStatus(enum.Enum):
    """Status of a debtor's payment for a bill."""
    pending = "pending"
    paid = "paid"


# USER MODEL
class User(db.Model):
    """
    Registered user of the system.
    Users can create bills and owe money on bills created by others.
    """

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_admin = db.Column(db.Boolean, default=False)

    # Relationships
    bills_created = relationship("Bill", back_populates="creator", cascade="all, delete-orphan")
    debts = relationship("Debtor", back_populates="user", cascade="all, delete-orphan")
    login_logs = relationship("LoginLog", back_populates="user", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User {self.id} {self.email}>"



# BILL MODEL
class Bill(db.Model):
    """
    Represents a bill created by a user, shared with multiple debtors.
    """

    __tablename__ = "bills"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.Enum(BillStatus), default=BillStatus.pending, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    receipt = db.Column(db.LargeBinary)

    # Relationships
    creator = relationship("User", back_populates="bills_created")
    debtors = relationship("Debtor", back_populates="bill", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Bill {self.id} {self.title}>"


# DEBTOR MODEL
class Debtor(db.Model):
    """
    Represents a user who owes money for a bill.
    """

    __tablename__ = "debtors"

    id = db.Column(db.Integer, primary_key=True)
    bill_id = db.Column(db.Integer, db.ForeignKey("bills.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    amount_owed = db.Column(db.Numeric(10, 2), nullable=False)
    amount_paid = db.Column(db.Numeric(10, 2), default=Decimal("0.00"))
    status = db.Column(db.Enum(DebtorStatus), default=DebtorStatus.pending, nullable=False)

    # Relationships
    bill = relationship("Bill", back_populates="debtors")
    user = relationship("User", back_populates="debts")

    __table_args__ = (
        db.UniqueConstraint("bill_id", "user_id", name="unique_debtor_per_bill"),
    )

    def __repr__(self):
        return f"<Debtor {self.id} Bill:{self.bill_id} User:{self.user_id}>"



# LOGIN LOG MODEL
class LoginLog(db.Model):
    """
    Records login attempts for auditing and security monitoring.
    """

    __tablename__ = "login_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(45))
    success = db.Column(db.Boolean, default=True)

    # Relationships
    user = relationship("User", back_populates="login_logs")

    def __repr__(self):
        return f"<LoginLog {self.id} User:{self.user_id} Success:{self.success}>"