from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required

from services.telephony import (
    TelephonyError,
    get_forward_destination,
    set_forward_destination,
    validate_destination,
)

main = Blueprint("main", __name__)


@main.get("/")
@login_required
def index():
    try:
        destination = get_forward_destination()
        error = None
    except TelephonyError as exc:
        current_app.logger.exception("Could not retrieve forwarding status")
        destination = ""
        error = str(exc)

    return render_template(
        "main/index.html",
        destination=destination,
        error=error,
    )


@main.post("/redirect")
@login_required
def update_redirect():
    destination = request.form.get("number", "").strip()
    if not validate_destination(destination):
        flash("Vul een geldig telefoonnummer in.", "error")
        return redirect(url_for("main.index"))

    try:
        set_forward_destination(destination)
    except TelephonyError as exc:
        current_app.logger.exception("Could not update forwarding destination")
        flash(str(exc), "error")
        return redirect(url_for("main.index"))

    flash("De doorschakeling is aangepast.", "success")
    return redirect(url_for("main.index"))
