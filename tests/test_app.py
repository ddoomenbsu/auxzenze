from unittest.mock import Mock

from services import telephony


def test_home_redirects_to_login_when_not_authenticated(client):
    response = client.get("/")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login?next=%2F")


def test_login_rejects_invalid_password(client):
    response = client.post(
        "/login",
        data={"username": "admin", "password": "wrong-password"},
    )

    assert response.status_code == 200
    assert b"Ongeldige gebruikersnaam of wachtwoord" in response.data


def test_login_accepts_valid_password(client):
    response = client.post(
        "/login",
        data={"username": "admin", "password": "test-password-123"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_login_requires_csrf_token(app, client):
    app.config["WTF_CSRF_ENABLED"] = True

    response = client.post(
        "/login",
        data={"username": "admin", "password": "test-password-123"},
    )

    assert response.status_code == 400


def test_create_admin_command_uses_environment(app, monkeypatch):
    monkeypatch.setenv("INITIAL_ADMIN_USERNAME", "second-admin")
    monkeypatch.setenv("INITIAL_ADMIN_PASSWORD", "a-unique-password-123")

    result = app.test_cli_runner().invoke(args=["create-admin"])

    assert result.exit_code == 0
    with app.app_context():
        from models import User

        user = User.query.filter_by(username="second-admin").one()
        assert user.check_password("a-unique-password-123")


def test_home_displays_provider_destination(authenticated_client, monkeypatch):
    response = Mock()
    response.content = (
        b'<VoiceMessagingGreetings xmlns="http://schema.broadsoft.com/xsi">'
        b"<greetingOnlyForwardDestination>+31201234567"
        b"</greetingOnlyForwardDestination></VoiceMessagingGreetings>"
    )
    response.raise_for_status.return_value = None
    get = Mock(return_value=response)
    monkeypatch.setattr(telephony.requests, "get", get)

    page = authenticated_client.get("/")

    assert page.status_code == 200
    assert b"+31201234567" in page.data
    get.assert_called_once()


def test_update_rejects_invalid_destination(authenticated_client, monkeypatch):
    put = Mock()
    monkeypatch.setattr(telephony.requests, "put", put)

    response = authenticated_client.post(
        "/redirect",
        data={"number": "<script>alert(1)</script>"},
    )

    assert response.status_code == 302
    put.assert_not_called()


def test_update_sends_destination_to_provider(authenticated_client, monkeypatch):
    response = Mock()
    response.raise_for_status.return_value = None
    put = Mock(return_value=response)
    monkeypatch.setattr(telephony.requests, "put", put)

    result = authenticated_client.post(
        "/redirect",
        data={"number": "+31 20 123 4567"},
    )

    assert result.status_code == 302
    put.assert_called_once()
    sent_body = put.call_args.kwargs["data"]
    assert b"+31 20 123 4567" in sent_body
    assert put.call_args.kwargs["verify"] is True
