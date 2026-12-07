import pytest

from app import create_app
from extensions import db
from models import User


@pytest.fixture()
def app(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key-not-for-production",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.sqlite'}",
            "WTF_CSRF_ENABLED": False,
            "XSI_BASE_URL": "https://provider.test/user/",
            "XSI_USER": "test-user",
            "XSI_PASSWORD": "test-password",
            "XSI_USER_ID": "test-id",
            "XSI_TIMEOUT_SECONDS": 2,
        }
    )

    with app.app_context():
        db.create_all()
        user = User(username="admin")
        user.set_password("test-password-123")
        db.session.add(user)
        db.session.commit()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def authenticated_client(client):
    client.post(
        "/login",
        data={"username": "admin", "password": "test-password-123"},
    )
    return client
