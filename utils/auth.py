from functools import wraps

from flask import abort, redirect, request, url_for
from flask_login import current_user, login_required


def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)

        return f(*args, **kwargs)

    return decorated_function


def organiser_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_organiser:
            abort(403)

        return f(*args, **kwargs)

    return decorated_function


def has_current_event_access():
    """Return whether the viewer may access participant-specific data."""
    if not current_user.is_authenticated:
        return False

    if current_user.is_admin or current_user.is_organiser:
        return True

    if current_user.player_id is None:
        return False

    from utils import database, db_entities

    player_data = database.get_player_by_id(
        current_user.player_id
    )

    if player_data is None:
        return False

    player = db_entities.Player(player_data)

    if player.team_id is None:
        return False

    return database.get_team_by_id(
        player.team_id
    ) is not None


def participant_required(f):
    """Require current roster membership or authorised staff access."""
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not has_current_event_access():
            if (
                current_user.player_id is None
                and request.method == "GET"
                and request.endpoint in {
                    "user_routes.team_landing",
                    "user_routes.team",
                    "user_routes.player_landing",
                    "user_routes.player",
                    "user_routes.submit_evidence",
                }
            ):
                return redirect(
                    url_for(
                        "user_routes.account",
                        link_required=1
                    )
                )

            abort(403)

        return f(*args, **kwargs)

    return decorated_function
