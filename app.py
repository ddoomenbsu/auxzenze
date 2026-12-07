import os
from datetime import date

import click
from flask import Flask

from blueprints.auth import auth
from blueprints.main import main
from config import Config
from extensions import csrf, db, login_manager
from models import User


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("Set SECRET_KEY in the environment before starting the app.")

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Log in om deze pagina te bekijken."
    login_manager.login_message_category = "error"

    app.register_blueprint(auth)
    app.register_blueprint(main)

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        return db.session.get(User, int(user_id))

    @app.context_processor
    def inject_current_year() -> dict[str, int]:
        return {"current_year": date.today().year}

    @app.cli.command("create-admin")
    def create_admin() -> None:
        """Create the initial admin using INITIAL_ADMIN_USERNAME/PASSWORD."""
        username = os.getenv("INITIAL_ADMIN_USERNAME", "").strip()
        password = os.getenv("INITIAL_ADMIN_PASSWORD", "")
        if not username or len(username) > 80 or not password:
            raise click.ClickException(
                "Set INITIAL_ADMIN_USERNAME (at most 80 characters) and "
                "INITIAL_ADMIN_PASSWORD first."
            )
        if len(password) < 12:
            raise click.ClickException(
                "INITIAL_ADMIN_PASSWORD must contain at least 12 characters."
            )

        db.create_all()
        if User.query.filter_by(username=username).first() is not None:
            raise click.ClickException(
                f"An account named {username!r} already exists."
            )

        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Admin account {username!r} created.")

    return app


if __name__ == "__main__":
    create_app().run()
