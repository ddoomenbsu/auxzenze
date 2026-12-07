from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_user, logout_user

from models import User

auth = Blueprint("auth", __name__)


@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = (
            User.query.filter_by(username=username).first()
            if len(username) <= 80
            else None
        )

        if user is not None and user.check_password(password):
            login_user(user)
            return redirect(url_for("main.index"))

        flash("Ongeldige gebruikersnaam of wachtwoord.", "error")

    return render_template("auth/login.html")


@auth.post("/logout")
def logout():
    logout_user()
    flash("Je bent uitgelogd.", "success")
    return redirect(url_for("auth.login"))
