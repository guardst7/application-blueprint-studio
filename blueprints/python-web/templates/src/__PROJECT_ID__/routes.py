"""Map GET pages and POST form actions to the records service."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue

from .domain import InvalidRecord
from .service import RecordService


def record_routes(service: RecordService) -> Blueprint:
    """Create controllers with an explicitly supplied application service."""
    routes = Blueprint("records", __name__)

    @routes.get("/")
    def index() -> str:
        return render_template("records/index.html", records=service.list())

    @routes.route("/records/new", methods=["GET", "POST"])
    def create() -> ResponseReturnValue:
        return form()

    @routes.get("/records/<int(max=9223372036854775807):identifier>")
    def detail(identifier: int) -> str:
        return render_template("records/detail.html", record=service.get(identifier))

    @routes.route("/records/<int(max=9223372036854775807):identifier>/edit", methods=["GET", "POST"])
    def edit(identifier: int) -> ResponseReturnValue:
        return form(identifier)

    @routes.route("/records/<int(max=9223372036854775807):identifier>/delete", methods=["GET", "POST"])
    def delete(identifier: int) -> ResponseReturnValue:
        if request.method == "GET":
            return render_template("records/delete.html", record=service.get(identifier))
        service.delete(identifier)
        flash("Record deleted.", "success")
        return redirect(url_for(".index"), code=303)

    def form(identifier: int | None = None) -> ResponseReturnValue:
        if request.method == "GET":
            values = service.get(identifier) if identifier is not None else {"title": "", "notes": ""}
            return render_template("records/form.html", values=values, errors={}, identifier=identifier)
        values = {key: request.form.get(key, "") for key in ("title", "notes")}
        try:
            saved = service.save(values["title"], values["notes"], identifier)
        except InvalidRecord as error:
            return render_template("records/form.html", values=values, errors=error.fields, identifier=identifier), 422
        flash("Record created." if identifier is None else "Changes saved.", "success")
        return redirect(url_for(".detail", identifier=saved), code=303)

    return routes
