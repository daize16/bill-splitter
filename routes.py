from flask import Blueprint, render_template, request, redirect, url_for, session, flash, abort, Response
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Message
from sqlalchemy.orm import joinedload


from decimal import Decimal
from models import db, User, Bill, Debtor, LoginLog, BillStatus, DebtorStatus
from decorators import login_required, admin_required

routes = Blueprint("routes", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg"}


# -- HELPERS --
def allowed_file(filename):
    """Validate uploaded receipt file extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# -- ROUTES --

# HOME
@routes.route("/")
def home():
    """Render landing page."""
    return render_template("index.html")

# REGISTER
@routes.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user."""

    if request.method == "POST":

        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")

        if not name or not email or not password:
            flash("All fields required", "error")
            return redirect(url_for("routes.register"))

        if len(password) < 8:
            flash("Password must be at least 8 characters", "error")
            return redirect(url_for("routes.register"))

        if User.query.filter_by(email=email).first():
            flash("Email already registered", "error")
            return redirect(url_for("routes.register"))

        password_hash = generate_password_hash(password)

        try:
            user = User(name=name, email=email, password_hash=password_hash)
            db.session.add(user)
            db.session.commit()

        except Exception:
            db.session.rollback()
            flash("Registration failed", "danger")
            return redirect(url_for("routes.register"))

        flash("Account created", "success")
        return redirect(url_for("routes.login"))

    return render_template("register.html")

# LOGIN 
@routes.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate user and start session."""

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter_by(email=email).first()
        success = user and check_password_hash(user.password_hash, password)

        log = LoginLog(
            user_id=user.id if user else None,
            ip_address=request.remote_addr,
            success=bool(success)
        )

        db.session.add(log)
        db.session.commit()

        if not success:
            flash("Invalid login credentials", "danger")
            return redirect(url_for("routes.login"))

        session["user_id"] = user.id

        if user.is_admin:
            return redirect(url_for("routes.admin_dashboard"))

        return redirect(url_for("routes.dashboard"))

    return render_template("login.html")


# LOGOUT
@routes.route("/logout")
@login_required
def logout():
    """End user session."""
    session.clear()
    return redirect(url_for("routes.home"))


# PASSWORD RECOVERY
@routes.route("/recover", methods=["POST"])
def recover():
    """
    Request a password reset link via email.
    """
    email = request.form.get("email")
    if not email:
        flash("Email is required.", "error")
        return redirect(url_for("login_page"))

    user = User.query.filter_by(email=email).first()
    if user:
        try:
            token = serializer.dumps(user.email, salt="password-recovery-salt")
            reset_url = url_for("reset_password", token=token, _external=True)
            msg = Message(
                subject="Password Reset Request",
                recipients=[user.email],
                body=f"Click the link to reset your password: {reset_url}"
            )
            mail.send(msg)
            flash("Password reset email sent. Check your inbox.", "success")
        except Exception as e:
            flash(f"Failed to send email: {e}", "danger")
    else:
        flash("Email not found.", "error")

    return redirect(url_for("login_page"))


@routes.route("/reset/<token>", methods=["GET", "POST"])
def reset_password(token):
    """
    Reset password form accessed via secure token.
    """
    try:
        email = serializer.loads(token, salt="password-recovery-salt", max_age=3600)
    except Exception:
        flash("The reset link is invalid or expired.", "error")
        return redirect(url_for("login_page"))

    if request.method == "POST":
        new_password = request.form.get("password")
        if not new_password or len(new_password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return render_template("reset_password.html")
        user = User.query.filter_by(email=email).first_or_404()
        try:
            user.password_hash = generate_password_hash(new_password, method="pbkdf2:sha256:260000")
            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("login_page"))
        except Exception as e:
            db.session.rollback()
            flash(f"Failed to update password: {e}", "danger")

    return render_template("reset_password.html")




# DASHBOARD 
@routes.route("/dashboard")
@login_required
def dashboard():
    user_id = session.get("user_id")
    user = User.query.get_or_404(user_id)

    if user.is_admin:
        return redirect(url_for("routes.admin_dashboard"))

    users = User.query.all()
    filter_type = request.args.get("filter", "owe")
    status_filter = request.args.get("status_filter", "all")  # for all bills

    # You Owe -> bills where user still owes money
    debtor_entries = Debtor.query.filter_by(user_id=user_id).all()
    bill_ids_owe = {d.bill_id for d in debtor_entries if d.amount_owed > d.amount_paid}
    you_owe_bills = Bill.query.options(joinedload(Bill.debtors)) \
        .filter(Bill.id.in_(bill_ids_owe)).order_by(Bill.created_at.desc()).all()

    # You Are Owed -> bills created by user with at least one unpaid debtor
    created_bills = Bill.query.options(joinedload(Bill.debtors)) \
        .filter_by(created_by=user_id).order_by(Bill.created_at.desc()).all()
    you_are_owed_bills = [b for b in created_bills if any(d.amount_owed > d.amount_paid for d in b.debtors)]

    # Compute totals and user_status
    total_owe = Decimal("0.00")
    for bill in you_owe_bills:
        user_owed = sum(d.amount_owed - d.amount_paid for d in bill.debtors if d.user_id == user_id)
        total_owe += user_owed
        bill.user_owed = float(user_owed)
        bill.user_status = BillStatus.paid if user_owed <= 0 else BillStatus.pending

    total_owed = Decimal("0.00")
    for bill in you_are_owed_bills:
        owed_to_me = sum(d.amount_owed - d.amount_paid for d in bill.debtors if d.user_id != user_id)
        total_owed += owed_to_me
        bill.owed_to_me = float(owed_to_me)
        bill.user_status = BillStatus.paid if owed_to_me <= 0 else BillStatus.pending

    # All bills
    all_bills = Bill.query.options(joinedload(Bill.debtors), joinedload(Bill.creator)) \
        .order_by(Bill.created_at.desc()).all()
    for bill in all_bills:
        bill.user_status = bill.status
        bill.user_owed = float(sum(d.amount_owed - d.amount_paid for d in bill.debtors if d.user_id == user_id))
        bill.owed_to_me = float(sum(d.amount_owed - d.amount_paid for d in bill.debtors
                                   if bill.created_by == user_id and d.user_id != user_id))

    all_bills_query = Bill.query.options(
        joinedload(Bill.debtors),
        joinedload(Bill.creator)
    ).order_by(Bill.created_at.desc())

    # Apply status filter
    if status_filter != "all":
        all_bills_query = all_bills_query.filter(Bill.status == BillStatus(status_filter))

    all_bills = all_bills_query.all()

    # Precompute amounts for display
    for bill in all_bills:
        bill.user_owed = float(sum(d.amount_owed - d.amount_paid for d in bill.debtors if d.user_id == user_id))
        bill.owed_to_me = float(sum(d.amount_owed - d.amount_paid for d in bill.debtors
                                if bill.created_by == user_id and d.user_id != user_id))

    return render_template(
        "dashboard.html",
        users=users,
        name=user.name,
        filter_type=filter_type,
        status_filter=status_filter,
        total_owe=float(total_owe),
        total_owed=float(total_owed),
        you_owe_bills=you_owe_bills,
        you_are_owed_bills=you_are_owed_bills,
        all_bills=all_bills
    )

# --- BILLS --
# CREATE BILL ROUTE
@login_required
@routes.route("/create_bill", methods=["POST"])
def create_bill():
    user_id = session["user_id"]
    title = request.form.get("title", "").strip()
    amount_str = request.form.get("amount", "").strip()

    if not title or not amount_str:
        flash("Title and amount are required.", "danger")
        return redirect(url_for("routes.dashboard"))

    try:
        amount = Decimal(amount_str)
        if amount <= 0:
            raise ValueError
    except:
        flash("Invalid amount.", "danger")
        return redirect(url_for("routes.dashboard"))

    file = request.files.get("receipt")
    receipt_data = None
    if file and allowed_file(file.filename):
        receipt_data = file.read()
    elif file and file.filename:
        flash("Invalid file type.", "danger")
        return redirect(url_for("routes.dashboard"))

    try:
        # Create Bill with enum status
        bill = Bill(title=title, amount=amount, created_by=user_id, status=BillStatus.pending, receipt=receipt_data)
        db.session.add(bill)
        db.session.flush()  # Get bill.id

        debtors_to_add = []

        # Equal split
        selected_users = request.form.getlist("users")
        # Custom splits: custom_<user_id> = amount
        custom_splits = {
            int(uid.split("_")[1]): Decimal(val)
            for uid, val in request.form.items()
            if uid.startswith("custom_") and val
        }

        if selected_users and not custom_splits:
            total_people = len(selected_users) + 1
            split_amount = amount / total_people
            for u_id in selected_users:
                debtors_to_add.append(Debtor(bill_id=bill.id, user_id=int(u_id), amount_owed=split_amount, status=DebtorStatus.pending))

        for u_id, amt in custom_splits.items():
            if amt > 0:
                debtors_to_add.append(Debtor(bill_id=bill.id, user_id=u_id, amount_owed=amt, status=DebtorStatus.pending))

        db.session.add_all(debtors_to_add)
        db.session.commit()
        flash("Bill created and participants notified!", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Failed to create bill: {e}", "danger")

    return redirect(url_for("routes.dashboard"))


# EDIT BILL
@login_required
@routes.route("/edit_bill", methods=["POST"])
def edit_bill():
    user_id = session["user_id"]
    bill_id = request.form.get("bill_id")

    if not bill_id:
        flash("Bill ID is required.", "danger")
        return redirect(url_for("routes.dashboard"))

    bill = Bill.query.get_or_404(bill_id)

    if bill.created_by != user_id:
        abort(403)

    # Get title and amount
    title = request.form.get("title", "").strip()
    amount_str = request.form.get("amount", "").strip()

    if not title or not amount_str:
        flash("Title and amount are required.", "danger")
        return redirect(url_for("routes.dashboard"))

    # Validate amount
    try:
        amount = Decimal(amount_str)
        if amount <= 0:
            raise ValueError
    except:
        flash("Invalid amount.", "danger")
        return redirect(url_for("routes.dashboard"))

    # Update bill
    bill.title = title
    bill.amount = amount

    # Update receipt if uploaded
    file = request.files.get("receipt")
    if file and allowed_file(file.filename):
        bill.receipt = file.read()

    # Update debtor splits from modal custom inputs
    for debtor in bill.debtors:
        field_name = f"custom_{debtor.user_id}"
        if field_name in request.form:
            val = request.form.get(field_name).strip()
            try:
                new_amt = Decimal(val)
                if new_amt < 0:
                    continue
                debtor.amount_owed = new_amt
                debtor.status = DebtorStatus.paid if debtor.amount_paid >= new_amt else DebtorStatus.pending
            except:
                continue  # skip invalid values

    try:
        db.session.commit()
        flash("Bill updated successfully.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Failed to update bill: {e}", "danger")

    return redirect(url_for("routes.dashboard"))

# VIEW A BILL
@login_required
@routes.route("/view_bill/<int:bill_id>", methods=["GET"])
def view_bill(bill_id):
    """
    View details of a specific bill
    Only accessible by bill creator or debtors
    """
    user_id = session["user_id"]
    bill = Bill.query.get_or_404(bill_id)

    return render_template("bill_details.html", bill=bill)

# RECEIPT IMAGE OPEN - for viewing bill
@login_required
@routes.route("/bill_receipt/<int:bill_id>")
def bill_receipt(bill_id):
    """
    Return bill receipt image/PDF for authorized users only.
    """
    user_id = session["user_id"]
    bill = Bill.query.get_or_404(bill_id)

    if not bill.receipt:
        abort(404)

    mimetype = "application/pdf" if bill.receipt[:4] == b"%PDF" else "image/jpeg"
    return Response(bill.receipt, mimetype=mimetype)

# REMIND DEBTOR TO PAY BILL 
@login_required
@routes.route("/remind/<int:bill_id>/<int:debtor_id>", methods=["POST"])
def remind(bill_id, debtor_id):
    """
    Send email reminder to a debtor. Only bill creator can send reminders.
    """
    user_id = session["user_id"]
    bill = Bill.query.get_or_404(bill_id)
    if bill.created_by != user_id:
        abort(403)

    debtor = Debtor.query.filter_by(bill_id=bill.id, user_id=debtor_id).first_or_404()
    user = debtor.user

    subject = f"Reminder: Payment Due for Bill #{bill.id}"
    body = f"Hi {user.name},\n\nBill '{bill.title}' is pending.\nAmount: ${debtor.amount_owed - debtor.amount_paid}\nPlease pay promptly."
    
    try:
        msg = Message(subject=subject, recipients=[user.email], body=body)
        mail.send(msg)
        flash("Reminder sent successfully.", "success")
    except Exception as e:
        flash(f"Failed to send email: {e}", "danger")

    return redirect(url_for("routes.dashboard"))


# DELETE A BILL
@login_required
@routes.route("/delete_bill/<int:bill_id>", methods=["POST"])
def delete_bill(bill_id):
    """
    Delete a bill and its associated debtors.
    Only creator or admin can delete.
    """
    user_id = session["user_id"]
    user = User.query.get_or_404(user_id)
    bill = Bill.query.get_or_404(bill_id)

    if bill.created_by != user.id and not user.is_admin:
        abort(403)

    try:
        # Delete related debtors
        Debtor.query.filter_by(bill_id=bill.id).delete()
        db.session.delete(bill)
        db.session.commit()
        flash("Bill deleted successfully.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Failed to delete bill: {e}", "danger")

    return redirect(url_for("routes.admin_dashboard") if user.is_admin else url_for("routes.dashboard"))

# ARCHIVE A BILL
@login_required
@routes.route("/archive_bill/<int:bill_id>", methods=["POST"])
def archive_bill(bill_id):
    user_id = session["user_id"]
    user = User.query.get_or_404(user_id)
    bill = Bill.query.get_or_404(bill_id)

    if bill.created_by != user.id and not user.is_admin:
        abort(403)

    try:
        bill.status = BillStatus.archived
        db.session.commit()
        flash("Bill archived successfully.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Failed to archive bill: {e}", "danger")

    return redirect(url_for("routes.admin_dashboard") if user.is_admin else url_for("routes.dashboard"))

# PAYMENT BY DEBTOR
from flask import jsonify

@login_required
@routes.route("/settle_payment/<int:bill_id>", methods=["POST"])
def settle_payment(bill_id):
    user_id = session["user_id"]
    bill = Bill.query.get_or_404(bill_id)
    my_debt = Debtor.query.filter_by(bill_id=bill.id, user_id=user_id).first_or_404()

    if my_debt.status == DebtorStatus.paid:
        return jsonify({"status": "warning", "message": "No pending payment found for you."})

    try:
        paid_amount = Decimal(request.form.get("amount", "0"))
        remaining = my_debt.amount_owed - my_debt.amount_paid

        if paid_amount <= 0 or paid_amount > remaining:
            return jsonify({"status": "error", "message": "Invalid payment amount."})

        my_debt.amount_paid += paid_amount
        my_debt.status = (
            DebtorStatus.paid
            if my_debt.amount_paid >= my_debt.amount_owed
            else DebtorStatus.pending
        )

        db.session.commit()

        return jsonify({"status": "success", "message": "Payment recorded successfully!"})

    except Exception:
        db.session.rollback()
        return jsonify({"status": "error", "message": "Failed to process payment."})


# --- ADMIN ROUTES --

# ADMIN DASHBOARD
@admin_required
@routes.route("/admin")
def admin_dashboard():
    """
    Admin dashboard showing users, recent bills, and login logs.
    """
    users = User.query.all()
    bills = Bill.query.order_by(Bill.created_at.desc()).limit(10).all()
    login_logs = LoginLog.query.order_by(LoginLog.timestamp.desc()).limit(10).all()
    pending_bills = Bill.query.filter_by(status=BillStatus.pending).count()

    return render_template(
        "admin_dashboard.html",
        users=users,
        bills=bills,
        logs=login_logs,
        total_users=len(users),
        total_bills=len(bills),
        total_logs=len(login_logs),
    )


@admin_required
@routes.route("/admin/login_logs")
def admin_login_logs():
    """
    Admin view of login logs (latest 100 entries).
    """
    logs = LoginLog.query.order_by(LoginLog.timestamp.desc()).limit(100).all()
    return render_template("admin_login_logs.html", logs=logs)

@admin_required
@routes.route("/delete_user/<int:user_id>", methods=["POST"])
def delete_user(user_id):
    """
    Admin-only route to delete a user and all related data (bills, debtors, payments).
    """
    if session.get("user_id") == user_id:
        flash("Admin cannot be deleted.", "warning")
        return redirect(url_for("routes.admin_dashboard"))

    user_to_delete = User.query.get_or_404(user_id)

    try:
        # Delete all bills created by user
        for bill in user_to_delete.bills_created:
            Debtor.query.filter_by(bill_id=bill.id).delete()
            db.session.delete(bill)
        # Delete all debtor entries
        Debtor.query.filter_by(user_id=user_to_delete.id).delete()
        db.session.delete(user_to_delete)
        db.session.commit()
        flash(f"User '{user_to_delete.name}' deleted successfully.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Failed to delete user: {e}", "danger")

    return redirect(url_for("routes.admin_dashboard"))


