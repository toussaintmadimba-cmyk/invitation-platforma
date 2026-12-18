from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect, CSRFError
from sqlalchemy.exc import OperationalError

from .config import Config, validate_production_config

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()

# ✅ IMPORTANT: ton endpoint login s'appelle auth.login_get
login_manager.login_view = "auth.login_get"


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    validate_production_config(app.config)

    if app.config.get("TRUST_PROXY"):
        from werkzeug.middleware.proxy_fix import ProxyFix

        # Un seul proxy (Render) devant l'application.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    # --- INIT EXTENSIONS ---
    db.init_app(app)
    migrate.init_app(app, db, compare_type=True)
    login_manager.init_app(app)
    csrf.init_app(app)

    # --- USER LOADER ---
    from .models import User  # éviter circular import

    def discard_database_session():
        try:
            db.session.remove()
        except Exception:
            # Le nettoyage d'une connexion déjà rompue ne doit pas masquer
            # l'erreur de base qui sera traitée juste après.
            app.logger.warning(
                "Impossible de fermer proprement la session de base de données.",
                exc_info=True,
            )

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            parsed_user_id = int(user_id)
        except (TypeError, ValueError):
            return None

        try:
            user = db.session.get(User, parsed_user_id)
        except OperationalError:
            # La lecture est idempotente : après avoir abandonné la connexion
            # défectueuse, une seule nouvelle tentative est sûre.
            discard_database_session()
            app.logger.warning(
                "Connexion à la base interrompue pendant le chargement "
                "de l'utilisateur ; nouvelle tentative."
            )
            user = db.session.get(User, parsed_user_id)

        if user is None or not user.is_active:
            return None
        return user

    # --- BLUEPRINTS ---
    from .routes.auth import bp as auth_bp
    from .routes.admin import bp as admin_bp
    from .routes.client import bp as client_bp
    from .routes.public import bp as public_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(client_bp)
    app.register_blueprint(public_bp)

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        app.logger.warning("Requête CSRF refusée : %s", error.description)
        return render_template(
            "errors/csrf_error.html",
            reason=error.description,
        ), 400

    @app.errorhandler(OperationalError)
    def handle_database_unavailable(error):
        discard_database_session()
        app.logger.error(
            "Base de données temporairement indisponible.",
            exc_info=(type(error), error, error.__traceback__),
        )
        # Rendu direct pour ne pas exécuter le processeur de contexte de
        # Flask-Login, qui tenterait de relire l'utilisateur dans la base.
        template = app.jinja_env.get_template("errors/database_unavailable.html")
        return template.render(), 503

    return app
