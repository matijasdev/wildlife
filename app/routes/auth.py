from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    session,
    url_for
)

import secrets


from app.queries.users import (
    get_user_by_username,
    get_user_by_id,
    create_user
)


from app.queries.progress import (
    create_progress
)


from app.services.auth import (
    hash_password,
    verify_password
)


from app.queries.biomes import create_biomes



auth = Blueprint(
    "auth",
    __name__
)


def get_or_create_guest_user():
    """Return a private throwaway account for this browser session.

    Each visitor gets their own guest account so progress is never shared
    between people, unlike the old single ``demo`` login.
    """

    existing_id = session.get("user_id")

    if existing_id:

        user = get_user_by_id(existing_id)

        if user and user.is_guest:

            return user

    username = "guest_" + secrets.token_hex(4)

    user_id = create_user(
        username,
        hash_password(secrets.token_hex(32)),
        is_guest=1
    )

    create_progress(user_id)

    create_biomes(user_id)

    return get_user_by_id(user_id)



@auth.route(
    "/register",
    methods=["GET","POST"]
)
def register():


    if request.method == "POST":


        username = request.form.get(
            "username",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        if not username or not password:

            return render_template(
                "register.html",
                error="Please choose a username and a password.",
                username=username
            )

        if len(username) < 3:

            return render_template(
                "register.html",
                error="Username must be at least 3 characters.",
                username=username
            )

        if len(password) < 8:

            return render_template(
                "register.html",
                error="Password must be at least 8 characters.",
                username=username
            )


        existing = get_user_by_username(
            username
        )


        if existing:

            return render_template(
                "register.html",
                error="That username is already taken.",
                username=username
            )


        user_id = create_user(
            username,
            hash_password(password)
        )


        create_progress(
            user_id
        )

        create_biomes(user_id)


        session["user_id"] = user_id


        return redirect(
            url_for("main.home")
        )


    return render_template(
        "register.html"
    )




@auth.route(
    "/login",
    methods=["GET","POST"]
)
def login():


    if request.method == "POST":


        username = request.form.get(
            "username",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        if not username or not password:

            return render_template(
                "login.html",
                error="Please enter your username and password.",
                username=username
            )


        user = get_user_by_username(
            username
        )


        if user and verify_password(
            password,
            user.password_hash
        ):

            session["user_id"] = user.id

            return redirect(
                url_for("main.home")
            )


        return render_template(
            "login.html",
            error="Incorrect username or password.",
            username=username
        )


    return render_template(
        "login.html"
    )




@auth.route("/logout")
def logout():

    session.clear()

    return redirect(
        url_for("main.home")
    )




@auth.route(
    "/demo-login",
    methods=["POST"]
)
def demo_login():

    user = get_or_create_guest_user()

    session["user_id"] = user.id

    return redirect(
        url_for("game.play")
    )