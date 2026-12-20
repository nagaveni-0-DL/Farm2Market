from flask import Blueprint, current_app, request

from backend.services.data_service import read_catalogue

catalogue = Blueprint("catalogue", __name__)


@catalogue.get("/crops")
def crops():
    return read_catalogue(current_app.config["DATA_DIR"], "crops")


@catalogue.get("/markets")
def markets():
    rows = read_catalogue(current_app.config["DATA_DIR"], "markets")
    district = request.args.get("district", "").strip().casefold()
    if district:
        rows = [row for row in rows if row["district"].casefold() == district]
    return rows
