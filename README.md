
# SERVER: 

-- Mapplication with clear separation of cncerns --
* app.py: handles app creation and configuration.
routes.py: defines all endpoints for users, bills, payments, and admin actions.
* models.py: contains the well-normalized database schema with SQLAlchemy models.
* config.py: centralizes all configuration, including security and mail settings.


-- Error handling --
* implemented across routes: abort() for unauthorized access, try-except for database operations, and user feedback via flash messages


-- Security / validation: ---

* Authentication with secure password hashing (Werkzeug generate_password_hash) and session management

* Authorization with decorators: login_required and admin_required to protect sensitive routes

* Input validation on all forms: email, password strength, amount validation, and file upload restrictions

* File upload security: only allows .png, .jpg, .jpeg and checks content presence.

* Password reset implemented with secure, time-limited tokens using itsdangerous.


-- Database design -- 

* User model: users can create bills and owe money.
* Bill model: represents bills, linked to creator and debtors.
* Debtor model: tracks owed amounts, payments, and status for each user
* LoginLog model: logs all login attempts for auditing

* Appropriate constraints: unique email per user, unique debtor per bill

* Relationships are fully mapped using SQLAlchemy relationship()

-- features --

User Management: Registration, login, logout, and admin-controlled user deletion etc.

Bills & Payments: Create, edit, delete, view, and archive bills; support equal and custom splits; track payments per debtor

Email Notifications: Password recovery, payment reminders, bill creation notifications via Flask-Mail

Dashboard: Displays bills owed and created, with totals and filtering by status (pending, paid, archived)

Admin Tools: Admin dashboard with user overview, recent bills, login logs, and pending bill counts

# CLIENT:

The client-side of the application provides the user interface and handles user interaction within the bill-splitting system. It is built using HTML, Tailwind CSS, JavaScript (jQuery), and Jinja templating, allowing the interface to dynamically display data provided by the Flask backend.

The main interface is the dashboard, which shows a personalised heading and an overview of the user’s bills. Two summary cards display the total amount the user owes and the amount owed to them. These cards also function as filters, allowing users to quickly switch between viewing bills they owe and bills owed to them.

Bills are displayed using a card-based layout. Each card includes the bill title, creation date, the relevant amount owed, and a colour-coded status indicator showing whether the bill is pending or paid. Each bill card links to a detailed bill page where more information can be viewed.

Users can further filter bills using status filters (all, pending, paid, archived). These filters update the dashboard by sending GET requests to the server.

A floating action button allows users to create new bills. Clicking the button opens a modal form where users can enter the bill description, amount, participants, and optionally upload a receipt image. Users can also edit bills they created, with the form automatically populated with the existing bill details.

JavaScript is used to manage interactive elements such as opening and closing modals, toggling between equal and custom split options, and pre-filling form fields. Tailwind CSS ensures the interface remains responsive and usable across different screen sizes.


### Reminder notifications

The system includes a reminder feature that allows users to notify participants who have not yet paid their share of a bill. On the bill details page, unpaid participants are shown with a Remind button. When clicked, a request is sent to the server to trigger a reminder email for that user. This helps ensure outstanding payments are not forgotten and improves communication between participants when settling shared expenses.

## Custom bill splitting

In addition to equal bill splitting, the system allows users to split bills using a custom split option. When this option is selected, the interface dynamically displays input fields for each participant, allowing the creator to assign a specific amount to each user.

This allows bills to be divided more accurately in situations where participants do not owe equal amounts, such as when individuals order different items or contribute different shares.


# USERS
dwaraka@example.com - dwarakapass
megan@example.com - meganpass
gustav@example.com - gustavpass
SUPERUSER: admin@example.com - SuperSecure123
