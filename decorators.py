from functools import wraps
from flask import session, redirect, url_for, flash
from models import User

def login_required(f):
    """Ensure a user is logged in before accessing a route."""
    @wraps(f)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            flash("Please login first.", "warning")
            return redirect(url_for("routes.login"))

        return f(*args, **kwargs)

    return wrapper


def admin_required(f):
    """Restrict access to admin users only."""
    @wraps(f)
    def wrapper(*args, **kwargs):

        user = User.query.get(session.get("user_id"))

        if not user or not user.is_admin:
            flash("Admin access required.", "danger")
            return redirect(url_for("routes.dashboard"))

        return f(*args, **kwargs)

    return wrapper