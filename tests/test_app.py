from unittest.mock import Mock

import pytest

from blueprints import auth
from services import telephony
from services import two_factor


def test_home_redirects_to_login_when_not_authenticated(client):
    response = client.get("/")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login?next=%2F")


def test_login_loads_tailwind_before_custom_theme(client):
    response = client.get("/login")

    tailwind_position = response.data.index(b"cdn.tailwindcss.com")
    config_position = response.data.index(b"tailwind.config")

    assert tailwind_position < config_position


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


def test_login_requires_two_factor_code(app, client, monkeypatch):
    app.config["TWO_FACTOR_ENABLED"] = True
    sent_codes = []
    monkeypatch.setattr(auth, "send_login_code", sent_codes.append)

    response = client.post(
        "/login",
        data={"username": "admin", "password": "test-password-123"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/2fa")
    assert len(sent_codes) == 1
    assert len(sent_codes[0]) == 6
    assert sent_codes[0].isdigit()
    with client.session_transaction() as login_session:
        assert login_session["two_factor_code_hash"] != sent_codes[0]
        assert "_user_id" not in login_session

    assert client.get("/").status_code == 302

    response = client.post("/2fa", data={"code": sent_codes[0]})

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    with client.session_transaction() as login_session:
        assert login_session["_user_id"] == "1"
        assert "two_factor_user_id" not in login_session


def test_two_factor_locks_after_max_attempts(app, client, monkeypatch):
    app.config["TWO_FACTOR_ENABLED"] = True
    app.config["TWO_FACTOR_MAX_ATTEMPTS"] = 2
    monkeypatch.setattr(auth, "send_login_code", lambda code: None)
    client.post(
        "/login",
        data={"username": "admin", "password": "test-password-123"},
    )

    client.post("/2fa", data={"code": "000000"})
    response = client.post("/2fa", data={"code": "111111"})

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    with client.session_transaction() as login_session:
        assert "two_factor_user_id" not in login_session
        assert "_user_id" not in login_session


def test_two_factor_code_expires(app, client, monkeypatch):
    app.config["TWO_FACTOR_ENABLED"] = True
    monkeypatch.setattr(auth, "send_login_code", lambda code: None)
    client.post(
        "/login",
        data={"username": "admin", "password": "test-password-123"},
    )
    with client.session_transaction() as login_session:
        login_session["two_factor_expires_at"] = 0

    response = client.get("/2fa")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_login_does_not_authenticate_when_email_fails(app, client, monkeypatch):
    app.config["TWO_FACTOR_ENABLED"] = True

    def fail_to_send(code):
        raise two_factor.TwoFactorEmailError("send failed")

    monkeypatch.setattr(auth, "send_login_code", fail_to_send)

    response = client.post(
        "/login",
        data={"username": "admin", "password": "test-password-123"},
    )

    assert response.status_code == 200
    assert b"verificatiecode kon niet worden verstuurd" in response.data
    with client.session_transaction() as login_session:
        assert "_user_id" not in login_session


def test_resend_two_factor_code_obeys_cooldown(app, client, monkeypatch):
    app.config["TWO_FACTOR_ENABLED"] = True
    sent_codes = []
    codes = iter(["123456", "654321"])
    monkeypatch.setattr(auth, "generate_code", lambda: next(codes))
    monkeypatch.setattr(auth, "send_login_code", sent_codes.append)
    client.post(
        "/login",
        data={"username": "admin", "password": "test-password-123"},
    )

    blocked = client.post("/2fa/resend")
    assert blocked.status_code == 302
    assert len(sent_codes) == 1

    with client.session_transaction() as login_session:
        login_session["two_factor_resend_after"] = 0
    resent = client.post("/2fa/resend")
    assert resent.status_code == 302
    assert len(sent_codes) == 2
    assert sent_codes[0] != sent_codes[1]


@pytest.mark.parametrize(
    "missing_setting",
    ["RESEND_API_KEY", "TWO_FACTOR_EMAIL", "RESEND_FROM_EMAIL"],
)
def test_resend_requires_complete_configuration(app, missing_setting):
    app.config[missing_setting] = ""

    with app.app_context(), pytest.raises(two_factor.TwoFactorEmailError):
        two_factor.send_login_code("123456")


def test_resend_sends_login_code_through_api(app, monkeypatch):
    response = Mock()
    response.raise_for_status.return_value = None
    post = Mock(return_value=response)
    monkeypatch.setattr(two_factor.requests, "post", post)

    with app.app_context():
        two_factor.send_login_code("123456")

    assert post.call_args.args[0] == "https://resend.test/emails"
    assert post.call_args.kwargs["headers"]["Authorization"] == (
        "Bearer test-resend-key"
    )
    assert post.call_args.kwargs["json"]["to"] == ["admin@example.com"]
    assert "123456" in post.call_args.kwargs["json"]["text"]
    assert post.call_args.kwargs["timeout"] == 2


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
