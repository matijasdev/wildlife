import json
import os

from flask import (
    Blueprint,
    current_app,
    render_template
)


main = Blueprint(
    "main",
    __name__
)



@main.route("/")
def home():

    return render_template(
        "home.html"
    )



@main.route("/how-to-play")
def how_to_play():

    return render_template(
        "how_to_play.html"
    )


@main.route("/credits")
def credits():
    """Credit the text and image sources required by their licences."""

    path = os.path.join(
        os.path.dirname(current_app.root_path),
        "data",
        "attribution.json"
    )

    with open(path, encoding="utf-8") as handle:
        attribution = json.load(handle)

    images = sorted(
        attribution["images"],
        key=lambda image: image["name"]
    )

    return render_template(
        "credits.html",
        attribution=attribution,
        images=images
    )