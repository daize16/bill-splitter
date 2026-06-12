from flask import Flask
from flask_mail import Mail
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from models import db
from routes import routes
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

# EXTENSIONS
db.init_app(app)
mail = Mail(app)
limiter = Limiter(app, key_func=get_remote_address)

# BLUEPRINTS
app.register_blueprint(routes)


if __name__ == "__main__":
    app.run(debug=True)

