import secrets
from collections import Counter

from flask import request, render_template, Blueprint, flash, redirect, url_for, abort, send_file
from flask_login import current_user
from werkzeug.utils import secure_filename

from routes import dink
from utils.auth import admin_required, organiser_required
from utils.branding import BOT_NAME
from utils import completion_notifications, database, db_entities, wom, wom_tracking
from utils.dink_evidence import resolve_dink_evidence_path
from utils.database import get_player_names, get_tile_names, get_tiles
from utils.spoofed_jsons.spoof_chat import spoof_chat
from utils.spoofed_jsons.spoof_drop import award_drop_json
from utils.spoofed_jsons.spoof_kc import kc_spoof_json
from utils.spoofed_jsons.spoof_pet import spoof_pet
from utils.osrs_tile_catalogue_preview import get_curated_tile_catalogue_summary
from utils.osrs_generated_board_preview import get_curated_generated_board_preview_summary
from utils.osrs_generated_board_live_tiles import (
    build_live_tile_payloads_from_generated_board_keys,
)
from utils.osrs_drop_tile_effort_preview import build_drop_tile_effort_preview_rows
from utils.osrs_capability_profiles import (
    build_capability_profiles_from_rostered_players,
)

admin_routes = Blueprint("admin_routes", __name__)

@admin_routes.route('/', methods=['GET'])
@admin_required
def home():
    return render_template('admin_templates/admin_home.html')


@admin_routes.route('/user_accounts', methods=['GET', 'POST'])
@admin_required
def user_accounts():
    if not current_user.is_organiser:
        abort(403)

    if request.method == 'POST':
        action = request.form.get(
            'action',
            'update_role'
        ).strip()

        target_user_id_raw = request.form.get(
            'user_id',
            ''
        ).strip()

        try:
            target_user_id = int(
                target_user_id_raw
            )
        except ValueError:
            flash(
                'Invalid dashboard user selected.',
                'danger'
            )
            return redirect(
                url_for('admin_routes.user_accounts')
            )

        if action == 'unlink_character':
            from flask import current_app, session
            from itsdangerous import BadData, URLSafeTimedSerializer

            serializer = URLSafeTimedSerializer(
                current_app.secret_key,
                salt="clanbeacon-organiser-character-unlink-v1"
            )

            token = request.form.get('unlink_token', '')
            session_nonce = session.get('character_unlink_nonce')

            try:
                state = serializer.loads(token, max_age=1800)
            except BadData:
                abort(400)

            if (
                not isinstance(state, dict)
                or not isinstance(session_nonce, str)
                or not isinstance(state.get("nonce"), str)
                or not secrets.compare_digest(
                    state["nonce"], session_nonce
                )
                or state.get("actor_id") != str(current_user.id)
                or state.get("user_id") != target_user_id
            ):
                abort(400)

            confirmation_username = request.form.get(
                "confirmation_username", ""
            )

            if confirmation_username != state["username"]:
                flash(
                    "Type the account username exactly to unlink its character.",
                    "danger"
                )
                return redirect(url_for('admin_routes.user_accounts'))

            try:
                result = database.unlink_dashboard_character(
                    target_user_id,
                    state["player_id"],
                    confirmation={
                        "username": confirmation_username,
                        "player_name": state["player_name"],
                        "reset_at": state["reset_at"]
                    }
                )
            except ValueError as error:
                flash(str(error), "danger")
            else:
                current_app.logger.info(
                    "Character unlink: organiser=%s user=%s player=%s",
                    current_user.id,
                    result["user_id"],
                    result["player_id"]
                )
                flash(
                    f'Unlinked {result["player_name"]} from '
                    f'{result["username"]}. Discord registration and '
                    'Dink verification have been reset. Character and '
                    'Bingo records have been preserved.',
                    "success"
                )

            return redirect(url_for('admin_routes.user_accounts'))

        if action == 'reset_password':
            target_user = database.get_user_by_id(
                target_user_id
            )
            confirmation_username = request.form.get(
                'confirmation_username',
                ''
            ).strip()

            if target_user is None:
                flash(
                    'Dashboard user not found.',
                    'danger'
                )
            elif confirmation_username != target_user.username:
                flash(
                    f'Type {target_user.username} exactly to reset this password.',
                    'danger'
                )
            else:
                temporary_password = secrets.token_urlsafe(
                    12
                )

                try:
                    database.reset_user_password(
                        target_user_id,
                        temporary_password
                    )
                except ValueError as error:
                    flash(
                        str(error),
                        'danger'
                    )
                else:
                    flash(
                        f'Reset password for {target_user.username}. '
                        f'Temporary password: {temporary_password}',
                        'success'
                    )

            return redirect(
                url_for('admin_routes.user_accounts')
            )

        if action != 'update_role':
            flash(
                'Unknown user account action.',
                'danger'
            )
            return redirect(
                url_for('admin_routes.user_accounts')
            )

        account_role = request.form.get(
            'account_role',
            ''
        ).strip().upper()

        if account_role not in {
            'PLAYER',
            'ADMIN',
            'ORGANISER'
        }:
            flash(
                'Invalid dashboard role selected.',
                'danger'
            )
            return redirect(
                url_for('admin_routes.user_accounts')
            )

        if (
            target_user_id == int(current_user.id)
            and account_role != 'ORGANISER'
        ):
            flash(
                'You cannot remove your own organiser access.',
                'danger'
            )
            return redirect(
                url_for('admin_routes.user_accounts')
            )

        try:
            updated_user = database.update_user_account_role(
                target_user_id,
                account_role
            )
        except ValueError as error:
            flash(
                str(error),
                'danger'
            )
            return redirect(
                url_for('admin_routes.user_accounts')
            )

        if updated_user is None:
            flash(
                'Dashboard user not found.',
                'danger'
            )
        else:
            updated_username = updated_user[1]

            flash(
                f'Updated {updated_username} to {account_role}.',
                'success'
            )

        return redirect(
            url_for('admin_routes.user_accounts')
        )

    users = database.get_dashboard_users()

    from flask import current_app, session
    from itsdangerous import URLSafeTimedSerializer

    if not isinstance(session.get("character_unlink_nonce"), str):
        session["character_unlink_nonce"] = secrets.token_urlsafe(32)

    serializer = URLSafeTimedSerializer(
        current_app.secret_key,
        salt="clanbeacon-organiser-character-unlink-v1"
    )

    unlink_forms = {}
    displayed_users = {user[0]: user for user in users}

    for (
        user_id,
        username,
        player_id,
        player_name,
        reset_at,
        unlink_allowed
    ) in database.get_dashboard_character_unlink_states():
        displayed = displayed_users.get(user_id)

        if (
            not unlink_allowed
            or displayed is None
            or displayed[1] != username
            or displayed[5] != player_id
            or displayed[6] != player_name
        ):
            continue

        unlink_forms[user_id] = serializer.dumps({
            "nonce": session["character_unlink_nonce"],
            "actor_id": str(current_user.id),
            "user_id": user_id,
            "username": username,
            "player_id": player_id,
            "player_name": player_name,
            "reset_at": (
                reset_at.isoformat()
                if reset_at is not None
                else None
            )
        })

    return render_template(
        'admin_templates/user_accounts.html',
        users=users,
        unlink_forms=unlink_forms,
        account_roles=[
            'PLAYER',
            'ADMIN',
            'ORGANISER'
        ]
    )


@admin_routes.route('/dink_audit', methods=['GET'])
@admin_required
def dink_audit():
    audit_rows = database.get_recent_dink_auth_failures(
        limit=100
    )

    audit_entries = [
        {
            'audit_id': row[0],
            'failure_reason': row[1],
            'claimed_player_name': row[2],
            'claimed_dink_account_hash': row[3],
            'claimed_event_type': row[4],
            'request_format': row[5],
            'source_ip': row[6],
            'user_agent': row[7],
            'received_at': row[8]
        }
        for row in audit_rows
    ]

    return render_template(
        'admin_templates/dink_audit.html',
        audit_entries=audit_entries
    )


@admin_routes.route(
    '/dink_event/<int:event_id>/screenshot',
    methods=['GET']
)
@admin_required
def dink_event_screenshot(event_id):
    event = database.get_dink_event_by_id(
        event_id
    )

    if event is None:
        abort(404)

    absolute_path = resolve_dink_evidence_path(
        event_id=event_id,
        screenshot_path=event[8]
    )

    if absolute_path is None:
        abort(404)

    return send_file(
        absolute_path
    )

@admin_routes.route(
    '/dink_identities',
    methods=['GET', 'POST']
)
@admin_required
def dink_identities():
    if request.method == 'POST':
        action = request.form.get(
            'action',
            ''
        ).strip()

        if action != 'manual_link':
            flash(
                'Unknown player account action.',
                'danger'
            )
            return redirect(
                url_for('admin_routes.dink_identities')
            )

        dink_account_hash = request.form.get(
            'dink_account_hash',
            ''
        ).strip()

        player_id_value = request.form.get(
            'player_id',
            ''
        ).strip()

        if not dink_account_hash:
            flash(
                'The RuneScape account reference is missing.',
                'danger'
            )
            return redirect(
                url_for('admin_routes.dink_identities')
            )

        try:
            player_id = int(player_id_value)

            if player_id <= 0:
                raise ValueError

        except (TypeError, ValueError):
            flash(
                f'Please select a valid {BOT_NAME} player.',
                'danger'
            )
            return redirect(
                url_for('admin_routes.dink_identities')
            )

        result = database.manually_link_dink_identity(
            dink_account_hash,
            player_id
        )

        if result['status'] == 'LINKED':
            player = database.get_player_by_id(
                result['player_id']
            )

            player_name = (
                player[1]
                if player is not None
                else f"Player {result['player_id']}"
            )

            flash(
                f'RuneScape account matched to {player_name}. '
                'Any submissions waiting for review still need '
                'a staff decision.',
                'success'
            )

        elif result['status'] == 'IDENTITY_NOT_FOUND':
            flash(
                'That RuneScape account is no longer available.',
                'danger'
            )

        elif result['status'] == 'PLAYER_NOT_FOUND':
            flash(
                f'The selected {BOT_NAME} player no longer exists.',
                'danger'
            )

        elif result['status'] == 'IDENTITY_ALREADY_LINKED':
            flash(
                'That RuneScape account is already matched to '
                'a different player.',
                'danger'
            )

        elif result['status'] == 'PLAYER_ALREADY_LINKED':
            flash(
                'That player is already matched to another '
                'RuneScape account.',
                'danger'
            )

        else:
            flash(
                'The RuneScape account could not be matched.',
                'danger'
            )

        return redirect(
            url_for('admin_routes.dink_identities')
        )

    identity_rows = database.get_dink_identity_review_rows()

    identity_entries = []

    for row in identity_rows:
        stored_status = row[2]
        observations = row[9]
        conflicting_rsns = row[10] or []
        matching_player_id = row[11]
        existing_linked_hash = row[14]

        display_status = stored_status
        review_reason = None

        if stored_status == 'LINKED':
            review_reason = 'Account matched to a player'

        elif stored_status == 'CONFLICT':
            if conflicting_rsns:
                review_reason = (
                    'Different RuneScape names were seen '
                    'for this account'
                )
            elif existing_linked_hash:
                review_reason = (
                    'Player is already matched to another '
                    'RuneScape account'
                )
            else:
                review_reason = (
                    'Account match needs a staff check'
                )

        elif stored_status == 'PENDING':
            if (
                observations >= 3
                and matching_player_id is None
            ):
                display_status = 'PLAYER_NOT_FOUND'
                review_reason = (
                    'Seen 3 or more times, but no matching '
                    'bingo player was found'
                )
            elif observations < 3:
                review_reason = (
                    f'Seen {observations} of 3 times needed '
                    f'for automatic matching'
                )
            else:
                review_reason = (
                    'Account is still waiting to be checked'
                )

        identity_entries.append(
            {
                'dink_account_hash': row[0],
                'observed_rsn': row[1],
                'stored_status': stored_status,
                'display_status': display_status,
                'player_id': row[3],
                'linked_player_name': row[4],
                'linked_team_name': row[5],
                'first_seen': row[6],
                'last_seen': row[7],
                'linked_at': row[8],
                'observations': observations,
                'conflicting_rsns': conflicting_rsns,
                'matching_player_id': matching_player_id,
                'matching_player_name': row[12],
                'matching_team_name': row[13],
                'existing_linked_hash': existing_linked_hash,
                'review_reason': review_reason
            }
        )

    players_by_team = database.get_players_by_team()

    return render_template(
        'admin_templates/dink_identities.html',
        identity_entries=identity_entries,
        players_by_team=players_by_team
    )


@admin_routes.route(
    '/dink_events',
    methods=['GET', 'POST']
)
@admin_required
def dink_events():
    if request.method == 'POST':
        action = request.form.get(
            'action',
            ''
        ).strip()

        if action == 'invalidate_manual_evidence':
            evidence_id_value = request.form.get(
                'evidence_id',
                ''
            ).strip()

            try:
                evidence_id = int(
                    evidence_id_value
                )

                if evidence_id <= 0:
                    raise ValueError

            except (TypeError, ValueError):
                flash(
                    'Please select valid manual evidence.',
                    'danger'
                )
                return redirect(
                    url_for(
                        'admin_routes.dink_events'
                    )
                )

            reason_code = request.form.get(
                'reason_code',
                ''
            ).strip()

            reason = request.form.get(
                'reason',
                ''
            ).strip()

            if len(reason) > 500:
                flash(
                    (
                        'Additional invalidation details '
                        'cannot exceed 500 characters.'
                    ),
                    'danger'
                )
                return redirect(
                    url_for(
                        'admin_routes.dink_events'
                    )
                )

            try:
                result = database.invalidate_bingo_evidence(
                    subject_type='MANUAL_EVIDENCE',
                    subject_id=evidence_id,
                    reason_code=reason_code,
                    review_source='WEB',
                    reviewer_id=current_user.id,
                    reviewer_name=current_user.username,
                    details=reason
                )

            except ValueError as error:
                flash(
                    str(error),
                    'danger'
                )
                return redirect(
                    url_for(
                        'admin_routes.dink_events'
                    )
                )

            if result['status'] == 'INVALIDATED':

                completion_notifications.notify_tile_corrections(
                    result.get(
                        'reopened_tiles',
                        []
                    )
                )

                success_message = (
                    f'Manual evidence #{evidence_id} '
                    'was invalidated.'
                )

                replayed_count = len(
                    result.get(
                        'replayed_manual_evidence',
                        []
                    )
                )

                if replayed_count:
                    replayed_label = (
                        'submission'
                        if replayed_count == 1
                        else 'submissions'
                    )

                    success_message += (
                        f' {replayed_count} later accepted '
                        f'manual {replayed_label} '
                        'was replayed.'
                        if replayed_count == 1
                        else
                        f' {replayed_count} later accepted '
                        f'manual {replayed_label} '
                        'were replayed.'
                    )

                reopened_count = len(
                    result.get(
                        'reopened_tiles',
                        []
                    )
                )

                if reopened_count:
                    tile_label = (
                        'tile'
                        if reopened_count == 1
                        else 'tiles'
                    )

                    open_verb = (
                        'remains'
                        if reopened_count == 1
                        else 'remain'
                    )

                    success_message += (
                        f' {reopened_count} affected '
                        f'{tile_label} {open_verb} open '
                        'after reconciliation.'
                    )

                flash(
                    success_message,
                    'success'
                )

            else:
                flash(
                    (
                        'This manual evidence could not '
                        'be invalidated.'
                    ),
                    'danger'
                )

            return redirect(
                url_for(
                    'admin_routes.dink_events'
                )
            )

        if action in {
            'accept_manual_evidence',
            'accept_manual_evidence_with_mvp',
            'reject_manual_evidence'
        }:
            evidence_id_value = request.form.get(
                'evidence_id',
                ''
            ).strip()

            try:
                evidence_id = int(
                    evidence_id_value
                )

                if evidence_id <= 0:
                    raise ValueError

            except (TypeError, ValueError):
                flash(
                    'Please select valid manual evidence.',
                    'danger'
                )
                return redirect(
                    url_for(
                        'admin_routes.dink_events'
                    )
                )

            if action == 'reject_manual_evidence':
                reason_code = request.form.get(
                    'reason_code',
                    ''
                ).strip()

                reason = request.form.get(
                    'reason',
                    ''
                ).strip()

                if len(reason) > 500:
                    flash(
                        (
                            'Additional rejection details '
                            'cannot exceed 500 characters.'
                        ),
                        'danger'
                    )
                    return redirect(
                        url_for(
                            'admin_routes.dink_events'
                        )
                    )

                try:
                    result = database.reject_pending_manual_evidence(
                        evidence_id=evidence_id,
                        review_source='WEB',
                        reviewer_id=current_user.id,
                        reviewer_name=current_user.username,
                        reason=reason,
                        reason_code=reason_code
                    )

                except ValueError as error:
                    flash(
                        str(error),
                        'danger'
                    )
                    return redirect(
                        url_for(
                            'admin_routes.dink_events'
                        )
                    )

                if result['status'] == 'REJECTED':
                    flash(
                        f'Manual submission #{evidence_id} was rejected.',
                        'success'
                    )

                elif result['status'] == 'EVIDENCE_NOT_FOUND':
                    flash(
                        'That manual submission no longer exists.',
                        'danger'
                    )

                elif result['status'] == 'INVALID_STATUS':
                    flash(
                        (
                            f'Manual submission #{evidence_id} can no '
                            'longer be rejected because it is no longer '
                            'awaiting review.'
                        ),
                        'danger'
                    )

                elif result['status'] == 'EARLIER_PENDING_EVIDENCE':
                    flash(
                        result.get(
                            'message',
                            (
                                'An earlier submission for this tile '
                                'must be reviewed first.'
                            )
                        ),
                        'danger'
                    )

                else:
                    flash(
                        'The manual submission could not be rejected.',
                        'danger'
                    )

                return redirect(
                    url_for(
                        'admin_routes.dink_events'
                    )
                )

            try:
                result = database.accept_pending_manual_evidence(
                    evidence_id=evidence_id,
                    review_source='WEB',
                    reviewer_id=current_user.id,
                    reviewer_name=current_user.username,
                    award_lost_mvp=(
                        action == 'accept_manual_evidence_with_mvp'
                    )
                )

            except ValueError as error:
                flash(
                    str(error),
                    'danger'
                )
                return redirect(
                    url_for(
                        'admin_routes.dink_events'
                    )
                )

            if result.get(
                'newly_completed',
                False
            ):
                completion_notifications.notify_progress_completions(
                    [
                        {
                            'team_id': result['team_id'],
                            'tile_id': result['tile_id'],
                            'completed': True
                        }
                    ]
                )

            if result['status'] == 'ACCEPTED':
                message = (
                    f'Manual submission #{evidence_id} was accepted.'
                )

                if result.get(
                    'audit_only',
                    False
                ):
                    message += (
                        ' It was accepted for audit only because '
                        'the tile changed after submission.'
                    )

                elif result.get(
                    'late_review',
                    False
                ):
                    message += (
                        ' The tile had already completed before '
                        'this submission was reviewed.'
                    )

                late_review_points = float(
                    result.get(
                        'late_review_points',
                        0
                    )
                    or 0
                )

                lost_mvp = float(
                    result.get(
                        'lost_mvp_contribution',
                        0
                    )
                    or 0
                )

                if late_review_points > 0:
                    message += (
                        f' {late_review_points:g} discretionary '
                        'MVP points were awarded.'
                    )

                elif lost_mvp > 0:
                    message += (
                        ' No discretionary MVP points were awarded.'
                    )

                flash(
                    message,
                    'success'
                )

            elif result['status'] == 'EVIDENCE_NOT_FOUND':
                flash(
                    'That manual submission no longer exists.',
                    'danger'
                )

            elif result['status'] == 'INVALID_STATUS':
                flash(
                    (
                        f'Manual submission #{evidence_id} has '
                        'already been reviewed.'
                    ),
                    'danger'
                )

            elif result['status'] == 'EARLIER_PENDING_EVIDENCE':
                flash(
                    result.get(
                        'message',
                        (
                            'An earlier submission for this tile '
                            'must be reviewed first.'
                        )
                    ),
                    'danger'
                )

            else:
                flash(
                    result.get(
                        'message',
                        'This manual submission could not be accepted.'
                    ),
                    'danger'
                )

            return redirect(
                url_for(
                    'admin_routes.dink_events'
                )
            )

        event_id_value = request.form.get(
            'event_id',
            ''
        ).strip()

        try:
            event_id = int(event_id_value)

            if event_id <= 0:
                raise ValueError

        except (TypeError, ValueError):
            flash(
                'Please select a valid submission.',
                'danger'
            )
            return redirect(
                url_for('admin_routes.dink_events')
            )

        if action == 'reject_event':
            reason_code = request.form.get(
                'reason_code',
                ''
            ).strip()

            reason = request.form.get(
                'reason',
                ''
            ).strip()

            if len(reason) > 500:
                flash(
                    'Additional rejection details cannot exceed '
                    '500 characters.',
                    'danger'
                )
                return redirect(
                    url_for('admin_routes.dink_events')
                )

            try:
                result = database.reject_pending_dink_event(
                    event_id=event_id,
                    review_source='WEB',
                    reviewer_id=current_user.id,
                    reviewer_name=current_user.username,
                    reason=reason,
                    reason_code=reason_code
                )

            except ValueError as exc:
                flash(
                    str(exc),
                    'danger'
                )
                return redirect(
                    url_for('admin_routes.dink_events')
                )

            if result['status'] == 'REJECTED':
                flash(
                    f'Submission #{event_id} was rejected.',
                    'success'
                )

            elif result['status'] == 'EVENT_NOT_FOUND':
                flash(
                    'That submission no longer exists.',
                    'danger'
                )

            elif result['status'] == 'DUPLICATE_EVENT':
                flash(
                    'Duplicate submissions cannot be reviewed manually.',
                    'danger'
                )

            elif result['status'] == 'INVALID_STATUS':
                flash(
                    f'Submission #{event_id} can no longer '
                    'be rejected because it is no longer awaiting review.',
                    'danger'
                )

            else:
                flash(
                    'The submission could not be rejected.',
                    'danger'
                )

            return redirect(
                url_for('admin_routes.dink_events')
            )

        if action == 'accept_event':
            event = database.get_dink_event_by_id(
                event_id
            )

            if event is None:
                flash(
                    'That submission no longer exists.',
                    'danger'
                )
                return redirect(
                    url_for('admin_routes.dink_events')
                )

            if event[2] is not None:
                flash(
                    'Duplicate submissions cannot be reviewed manually.',
                    'danger'
                )
                return redirect(
                    url_for('admin_routes.dink_events')
                )

            if event[10] != 'PENDING_IDENTITY':
                flash(
                    f'Submission #{event_id} can no longer '
                    'be accepted because it is no longer awaiting review.',
                    'danger'
                )
                return redirect(
                    url_for('admin_routes.dink_events')
                )

            identity = database.get_dink_identity_by_hash(
                event[3]
            )

            if (
                identity is None
                or identity[3] != 'LINKED'
                or identity[1] is None
            ):
                flash(
                    'This submission cannot be accepted until '
                    'the RuneScape account has been checked.',
                    'danger'
                )
                return redirect(
                    url_for('admin_routes.dink_events')
                )

            try:
                event_progress = dink.get_dink_event_progress(
                    event[7]
                )

                result = database.process_dink_event_progress(
                    event_id=event_id,
                    player_id=identity[1],
                    event_progress=event_progress,
                    review_source='WEB',
                    reviewer_id=current_user.id,
                    reviewer_name=current_user.username
                )

            except ValueError as error:
                flash(
                    str(error),
                    'danger'
                )
                return redirect(
                    url_for('admin_routes.dink_events')
                )

            if result['status'] == 'IGNORED':
                dink.cleanup_ignored_dink_event(
                    event_id
                )

                flash(
                    f'Submission #{event_id} was accepted, '
                    'but it did not match any active bingo '
                    'progress.',
                    'info'
                )

            else:
                flash(
                    f'Submission #{event_id} was accepted '
                    'and bingo progress was updated.',
                    'success'
                )

            return redirect(
                url_for('admin_routes.dink_events')
            )

        flash(
            'Unknown submission review action.',
            'danger'
        )

        return redirect(
            url_for('admin_routes.dink_events')
        )

    event_rows = (
        database.get_pending_dink_event_review_rows()
    )

    event_entries = []

    for row in event_rows:
        if row[7] != 'LINKED' or row[9] is None:
            continue
        claimed_rsn = row[2]

        event_entries.append(
            {
                'event_id': row[0],
                'dink_account_hash': row[1],
                'claimed_rsn': claimed_rsn,
                'event_type': row[3],
                'raw_payload': row[4],
                'screenshot_path': row[5],
                'received_at': row[6],
                'linked_player_id': row[9],
                'linked_player_name': row[10],
                'linked_team_name': row[11]
            }
        )

    pending_manual_evidence_entries = (
        database.get_pending_manual_evidence_review_rows()
    )

    manual_evidence_entries = (
        database.get_accepted_manual_evidence_invalidation_rows()
    )

    return render_template(
        'admin_templates/dink_events.html',
        event_entries=event_entries,
        pending_manual_evidence_entries=(
            pending_manual_evidence_entries
        ),
        manual_evidence_entries=manual_evidence_entries
    )


def get_current_roster_capability_profiles():
    capability_result = build_capability_profiles_from_rostered_players(
        database.get_players_by_team(),
        fetch_player=wom.get_player,
    )

    if capability_result.failed_players:
        failed_player_names = ", ".join(
            failed_player["player_name"]
            for failed_player in capability_result.failed_players
        )

        flash(
            (
                "Could not fetch WOM capability data for: "
                f"{failed_player_names}."
            ),
            "warning",
        )

    return capability_result


@admin_routes.route('/bingo_setup/drop_tile_effort_preview', methods=['GET'])
@organiser_required
def drop_tile_effort_preview():
    rows = build_drop_tile_effort_preview_rows()

    return render_template(
        'admin_templates/drop_tile_effort_preview.html',
        rows=rows,
        row_count=len(
            rows
        ),
        counts_by_mode=dict(
            Counter(
                row.tile_mode
                for row in rows
            )
        ),
    )


def _build_experimental_procedural_kc_preview_inputs(
    capability_result, *, weekly_hours, tier_weights_text,
):
    """Build KC candidates from the existing event window and roster evidence.

    Only successful, complete WOM rosters are accepted in this first
    experimental preview. Reference team capacity is the mean roster size,
    not the weakest/strongest team. Both tier weights and weekly hours
    are supplied by the organiser for this experimental preview.
    """
    from collections import Counter
    from decimal import Decimal
    from collections.abc import Mapping

    from utils.osrs_procedural_effort_budget import (
        calculate_effective_character_hours,
    )
    from utils.osrs_procedural_killcount import (
        build_event_scaled_killcount_pool,
    )
    from utils.osrs_procedural_boss_rates import (
        PROVISIONAL_BOSS_KC_PER_HOUR,
    )
    from utils.osrs_tile_template_expansion import (
        STATIC_KILLCOUNT_TEMPLATES,
    )

    status = database.get_bingo_lifecycle_status()
    if not isinstance(status, Mapping):
        raise ValueError('A configured Bingo competition window is required.')
    # The existing lifecycle uses the imported WOM competition window.
    if not isinstance(tier_weights_text, str):
        raise ValueError('Enter five point-tier weights.')
    weight_parts = tier_weights_text.split(',')
    if len(weight_parts) != 5:
        raise ValueError('Enter exactly five comma-separated point-tier weights.')
    try:
        weights = {tier: Decimal(value.strip())
                   for tier, value in enumerate(weight_parts, start=1)}
    except (ArithmeticError, ValueError) as error:
        raise ValueError('Invalid point-tier weights.') from error
    # The existing allocator validates finite, positive, increasing weights.
    per_player_hours = calculate_effective_character_hours(
        status.get('starts_at'), status.get('ends_at'), weekly_hours=weekly_hours,
    )
    if per_player_hours <= 0:
        raise ValueError('Bingo competition hours must be positive.')

    evidence = getattr(capability_result, 'player_access_evidence', None)
    failures = getattr(capability_result, 'failed_players', None)
    profile_set = getattr(capability_result, 'profile_set', None)
    profiles = getattr(profile_set, 'profiles', None)
    if not isinstance(evidence, (tuple, list)) or not evidence:
        raise ValueError('Procedural KC requires rostered WOM player evidence.')
    if not isinstance(failures, (tuple, list)) or failures:
        raise ValueError('Resolve failed WOM player lookups before procedural KC preview.')
    if not isinstance(profiles, (tuple, list)) or not profiles:
        raise ValueError('Procedural KC requires participating team profiles.')

    counts = Counter()
    for player in evidence:
        if not isinstance(player, Mapping):
            raise ValueError('Invalid rostered WOM player evidence.')
        name = player.get('team_name')
        skills = player.get('skill_levels')
        if (
            not isinstance(name, str)
            or not name
            or name != name.strip()
            or not isinstance(skills, Mapping)
        ):
            raise ValueError('Incomplete WOM team or player skill evidence.')
        counts[name] += 1
    # The profile builder creates one profile per rostered team; refusing a
    # mismatch ensures we do not silently exclude a team with zero evidence.
    if len(profiles) != len(counts):
        raise ValueError('Some participating teams lack complete WOM evidence.')

    mean_roster_size = Decimal(sum(counts.values())) / Decimal(len(counts))
    team_hours = per_player_hours * mean_roster_size
    candidates = build_event_scaled_killcount_pool(
        STATIC_KILLCOUNT_TEMPLATES,
        kills_per_hour_by_boss=PROVISIONAL_BOSS_KC_PER_HOUR,
        team_character_hours=team_hours,
        tier_weights_by_point_value=weights,
    )
    return candidates, tuple(sorted(counts))


def _procedural_kc_summary_keys(summary):
    """Return the exact 25 tile identities shown in a generated preview."""
    from collections.abc import Mapping

    rows_by_tier = getattr(summary, 'rows_by_point_value', None)
    if not isinstance(rows_by_tier, Mapping):
        raise ValueError('Procedural preview has no valid tile rows.')
    keys = tuple(
        getattr(row, 'tile_key', None)
        for tier in sorted(rows_by_tier)
        for row in rows_by_tier[tier]
    )
    if (
        len(keys) != 25
        or any(not isinstance(key, str) or not key for key in keys)
        or len(set(keys)) != 25
    ):
        raise ValueError('Procedural preview must contain 25 distinct tiles.')
    return tuple(sorted(keys))


def _procedural_kc_input_fingerprint(
    capability_result, kc_candidates, team_names, *, weekly_hours, tier_weights_text,
):
    """Bind an Apply token to roster evidence, event dates and current KC rules."""
    from collections.abc import Mapping
    from datetime import datetime
    from hashlib import sha256
    import json
    from utils.osrs_generated_board_preview import build_generated_board_candidate_key
    from utils.osrs_procedural_boss_rates import PROVISIONAL_BOSS_KC_PER_HOUR

    status = database.get_bingo_lifecycle_status()
    if not isinstance(status, Mapping):
        raise ValueError('Bingo event dates are no longer configured.')
    starts_at, ends_at = status.get('starts_at'), status.get('ends_at')
    if not isinstance(starts_at, datetime) or not isinstance(ends_at, datetime):
        raise ValueError('Bingo event dates are missing or invalid.')
    if starts_at.tzinfo is None or ends_at.tzinfo is None or ends_at <= starts_at:
        raise ValueError('Bingo event dates must be timezone-aware and ordered.')

    roster = []
    evidence = getattr(capability_result, 'player_access_evidence', None)
    if not isinstance(evidence, (tuple, list)) or not evidence:
        raise ValueError('Player evidence is missing.')
    for player in evidence:
        if not isinstance(player, Mapping) or not isinstance(player.get('skill_levels'), Mapping):
            raise ValueError('Player evidence is incomplete.')
        team = player.get('team_name')
        name = player.get('player_name')
        if not isinstance(team, str) or not isinstance(name, str) or not team or not name:
            raise ValueError('Player identity or team membership is missing.')
        skill_levels = tuple(sorted((str(skill), str(level))
                                    for skill, level in player['skill_levels'].items()))
        roster.append((team, name, skill_levels))
    if len(set((row[0], row[1]) for row in roster)) != len(roster):
        raise ValueError('Duplicate roster players cannot establish a stable snapshot.')
    if set(row[0] for row in roster) != set(team_names):
        raise ValueError('Participating teams changed.')

    candidate_keys = tuple(sorted(build_generated_board_candidate_key(c)
                                  for c in kc_candidates))
    if len(candidate_keys) != len(set(candidate_keys)):
        raise ValueError('Ambiguous procedural KC candidates.')
    state = {
        'event_window': [starts_at.isoformat(), ends_at.isoformat()],
        'roster': sorted(roster),
        'team_names': sorted(team_names),
        'weekly_hours': str(weekly_hours),
        'tier_weights': str(tier_weights_text),
        'boss_rates': sorted((str(k), str(v)) for k, v in PROVISIONAL_BOSS_KC_PER_HOUR.items()),
        'procedural_kc_keys': candidate_keys,
    }
    return sha256(json.dumps(state, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


def _procedural_kc_token_serializer():
    from flask import current_app
    from itsdangerous import URLSafeTimedSerializer

    if not current_app.secret_key:
        raise ValueError('A configured application secret is required for procedural Apply.')
    return URLSafeTimedSerializer(
        current_app.secret_key,
        salt='clanbeacon-procedural-kc-board-preview-v1',
    )


def _sign_procedural_kc_preview(
    summary, capability_result, kc_candidates, team_names,
    *, weekly_hours, tier_weights_text,
):
    """Sign server-selected tile keys and their exact generation inputs."""
    payload = {
        'version': 1,
        'tile_keys': _procedural_kc_summary_keys(summary),
        'weekly_hours': str(weekly_hours),
        'tier_weights': str(tier_weights_text),
        'input_fingerprint': _procedural_kc_input_fingerprint(
            capability_result, kc_candidates, team_names,
            weekly_hours=weekly_hours, tier_weights_text=tier_weights_text,
        ),
    }
    return _procedural_kc_token_serializer().dumps(payload)


def _revalidate_procedural_kc_apply(
    submitted_keys, signed_preview, capability_result,
    *, weekly_hours, tier_weights_text,
):
    """Rebuild and validate exactly the signed 25 tiles, without database writes.

    Source dates, WOM evidence and provisional boss rate settings are refreshed;
    the existing board assembler validates all 25 preselected tiles. Only the
    KC objectives have newly verified team access; non-KC routes continue to
    use the existing legacy checks.
    """
    from itsdangerous import BadSignature
    from utils.board_generation import BoardAssemblyError
    from utils.osrs_generated_board_preview import (
        get_opt_in_procedural_killcount_board_preview_summary,
    )
    from utils.osrs_tile_catalogue import get_procedural_tile_generation_candidates

    if (
        not isinstance(submitted_keys, (tuple, list))
        or len(submitted_keys) != 25
        or any(not isinstance(key, str) or not key for key in submitted_keys)
        or len(set(submitted_keys)) != 25
    ):
        raise ValueError('Exactly 25 distinct previewed tile keys are required.')
    if not isinstance(signed_preview, str) or not signed_preview:
        raise ValueError('Procedural preview signature is missing.')
    try:
        snapshot = _procedural_kc_token_serializer().loads(
            signed_preview, max_age=7200,
        )
    except BadSignature as error:
        raise ValueError('Procedural preview signature is invalid or expired.') from error
    if not isinstance(snapshot, dict) or snapshot.get('version') != 1:
        raise ValueError('Invalid procedural preview snapshot.')
    if (
        snapshot.get('weekly_hours') != str(weekly_hours)
        or snapshot.get('tier_weights') != str(tier_weights_text)
        or snapshot.get('tile_keys') != list(sorted(submitted_keys))
    ):
        # JSON deserialisation converts tuples to lists.
        raise ValueError('Board tiles or generation settings differ from the signed preview.')

    kc_candidates, team_names = _build_experimental_procedural_kc_preview_inputs(
        capability_result,
        weekly_hours=weekly_hours,
        tier_weights_text=tier_weights_text,
    )
    fingerprint = _procedural_kc_input_fingerprint(
        capability_result, kc_candidates, team_names,
        weekly_hours=weekly_hours, tier_weights_text=tier_weights_text,
    )
    if snapshot.get('input_fingerprint') != fingerprint:
        raise ValueError('Event dates, player evidence or KC targets changed. Generate a new preview.')

    # Pin every signed tile. The existing assembler must validate the full
    # selection: source-family conflicts, point tiers and board constraints.
    # Capability ORDERING does not affect a fully pinned board; actual KC
    # eligibility is still checked against the current full WOM evidence.
    checked_summary = get_opt_in_procedural_killcount_board_preview_summary(
        killcount_candidates=kc_candidates,
        capability_result=capability_result,
        participating_team_names=team_names,
        capability_profiles=None,
        kept_tile_keys=tuple(submitted_keys),
    )
    if _procedural_kc_summary_keys(checked_summary) != tuple(sorted(submitted_keys)):
        raise ValueError('Reassembled board differs from the signed preview.')
    pool = get_procedural_tile_generation_candidates(
        killcount_candidates=kc_candidates,
    )
    # Fail closed if inputs change while the complete-board validation runs.
    if _procedural_kc_input_fingerprint(
        capability_result, kc_candidates, team_names,
        weekly_hours=weekly_hours, tier_weights_text=tier_weights_text,
    ) != fingerprint:
        raise ValueError('Bingo settings changed during validation. Generate a new preview.')
    return build_live_tile_payloads_from_generated_board_keys(
        tuple(submitted_keys), generation_candidates=pool,
    )


@admin_routes.route('/bingo_setup/generated_board_preview', methods=['GET', 'POST'])
@organiser_required
def generated_board_preview():
    apply_failed = False
    procedural_preview_token = ''
    generation_mode = (
        request.form.get('generation_mode', 'curated')
        if request.method == 'POST'
        else getattr(request, 'args', {}).get('generation_mode', 'curated')
    )
    if generation_mode not in ('curated', 'procedural_kc'):
        flash('Unknown board generation mode.', 'danger')
        return redirect(url_for('admin_routes.bingo_setup'))
    source = request.form if request.method == 'POST' else getattr(request, 'args', {})
    kc_weekly_hours = source.get('kc_weekly_hours', '20')
    kc_tier_weights = source.get('kc_tier_weights', '1,2,4,7,11')

    # Switching modes/parameters must never apply a board from another pool.
    if (
        request.method == 'POST'
        and request.form.get('action', 'reroll').strip() == 'apply_to_board'
        and (
            request.form.get('preview_generation_mode', 'curated') != generation_mode
            or (generation_mode == 'procedural_kc' and (
                request.form.get('preview_kc_weekly_hours', '20') != kc_weekly_hours
                or request.form.get('preview_kc_tier_weights', '1,2,4,7,11') != kc_tier_weights
            ))
        )
    ):
        flash('Board generation settings changed. Generate a fresh preview.', 'danger')
        return redirect(url_for('admin_routes.bingo_setup'))

    # Procedural Apply is a separate, signed and server-revalidated path.
    # Keep the legacy curated Apply branch below completely unchanged.
    if (
        generation_mode == 'procedural_kc'
        and request.method == 'POST'
        and request.form.get('action', 'reroll').strip() == 'apply_to_board'
    ):
        from utils.board_generation import BoardAssemblyError
        try:
            capability_result = get_current_roster_capability_profiles()
            procedural_payloads = _revalidate_procedural_kc_apply(
                tuple(request.form.getlist('current_tile_key')),
                request.form.get('procedural_preview_token', ''),
                capability_result,
                weekly_hours=kc_weekly_hours,
                tier_weights_text=kc_tier_weights,
            )
            database.replace_bingo_board_tiles(procedural_payloads)
        except (ValueError, BoardAssemblyError) as error:
            flash('Procedural board not applied: ' + str(error), 'danger')
            return redirect(url_for(
                'admin_routes.generated_board_preview',
                generation_mode='procedural_kc',
                kc_weekly_hours=kc_weekly_hours,
                kc_tier_weights=kc_tier_weights,
            ))
        flash('Validated procedural KC board applied successfully.', 'success')
        return redirect(url_for('board_routes.index'))

    if (
        request.method == 'POST'
        and request.form.get(
            'action',
            'reroll'
        ).strip() == 'apply_to_board'
    ):
        current_tile_keys = tuple(
            request.form.getlist(
                'current_tile_key'
            )
        )

        try:
            tile_payloads = (
                build_live_tile_payloads_from_generated_board_keys(
                    current_tile_keys
                )
            )

            database.replace_bingo_board_tiles(
                tile_payloads
            )
        except ValueError as error:
            flash(
                str(error),
                'danger'
            )
            apply_failed = True
        else:
            flash(
                'Generated Bingo board applied successfully.',
                'success'
            )

            return redirect(
                url_for('board_routes.index')
            )

    capability_result = get_current_roster_capability_profiles()

    current_tile_keys = ()
    kept_tile_keys = ()
    banned_tile_keys = ()

    if (
        request.method == 'POST'
        and request.form.get('preview_generation_mode', 'curated') == generation_mode
        and (
            generation_mode == 'curated'
            or (
                request.form.get('preview_kc_weekly_hours', '20') == kc_weekly_hours
                and request.form.get('preview_kc_tier_weights', '1,2,4,7,11') == kc_tier_weights
            )
        )
    ):
        current_tile_keys = tuple(
            request.form.getlist(
                'current_tile_key'
            )
        )

        if apply_failed:
            kept_tile_keys = current_tile_keys
            banned_tile_keys = ()
        else:
            kept_tile_keys = tuple(
                request.form.getlist(
                    'kept_tile_key'
                )
            )
            kept_tile_key_set = set(
                kept_tile_keys
            )
            banned_tile_keys = tuple(
                tile_key
                for tile_key in current_tile_keys
                if tile_key not in kept_tile_key_set
            )

    from utils.board_generation import BoardAssemblyError

    try:
        if generation_mode == 'procedural_kc':
            from utils.osrs_generated_board_preview import (
                get_opt_in_procedural_killcount_board_preview_summary,
            )
            kc_candidates, team_names = (
                _build_experimental_procedural_kc_preview_inputs(
                    capability_result, weekly_hours=kc_weekly_hours,
                    tier_weights_text=kc_tier_weights,
                )
            )
            summary = get_opt_in_procedural_killcount_board_preview_summary(
                killcount_candidates=kc_candidates,
                capability_result=capability_result,
                participating_team_names=team_names,
                capability_profiles=capability_result.profile_set,
                kept_tile_keys=kept_tile_keys,
                banned_tile_keys=banned_tile_keys,
            )
        else:
            summary = get_curated_generated_board_preview_summary(
                capability_profiles=capability_result.profile_set,
                kept_tile_keys=kept_tile_keys,
                banned_tile_keys=banned_tile_keys,
            )
        if generation_mode == 'procedural_kc':
            procedural_preview_token = _sign_procedural_kc_preview(
                summary, capability_result, kc_candidates, team_names,
                weekly_hours=kc_weekly_hours,
                tier_weights_text=kc_tier_weights,
            )
    except (BoardAssemblyError, ValueError) as error:
        flash(
            "Could not generate a valid Bingo board: " + str(error),
            "danger",
        )
        return redirect(url_for("admin_routes.bingo_setup"))

    return render_template(
        'admin_templates/generated_board_preview.html',
        summary=summary,
        kept_tile_keys=set(
            kept_tile_keys
        ),
        generation_mode=generation_mode,
        kc_weekly_hours=kc_weekly_hours,
        kc_tier_weights=kc_tier_weights,
        procedural_preview_token=procedural_preview_token,
    )

@admin_routes.route('/bingo_setup/tile_catalogue_preview', methods=['GET'])
@organiser_required
def tile_catalogue_preview():
    capability_result = get_current_roster_capability_profiles()

    return render_template(
        'admin_templates/tile_catalogue_preview.html',
        summary=get_curated_tile_catalogue_summary(
            capability_profiles=capability_result.profile_set,
        ),
    )


@admin_routes.route('/bingo_setup', methods=['GET', 'POST'])
@admin_required
def bingo_setup():
    competition_id = database.get_wom_competition_id()
    evidence_codeword = database.get_evidence_codeword() or ''
    default_hidden_tile_message = database.get_default_hidden_tile_message()
    stored_competition_id = competition_id
    competition = None
    teams = {}
    wom_player_ids = {}
    participant_count = 0
    conflicts = []
    import_plan = None
    recent_wom_refreshes = database.get_recent_wom_refresh_audit_rows()
    lifecycle_status = database.get_bingo_lifecycle_status() or {}

    if request.method == 'POST':
        competition_id = request.form.get(
            'competition_id',
            ''
        ).strip()

        action = request.form.get('action', 'preview')

        if action == 'refresh_wom_progress':
            if not current_user.is_organiser:
                abort(403)

            result = wom_tracking.try_process_wom_competition()

            if result is None:
                flash(
                    'A Wise Old Man refresh is already in progress. '
                    'Please try again shortly.',
                    'warning'
                )
                return redirect(
                    url_for('admin_routes.bingo_setup')
                )

            database.record_wom_refresh_audit(
                requested_by_user_id=current_user.id,
                requested_by_username=current_user.username,
                result=result
            )

            if result["competition_id"] is None:
                flash(
                    'No Wise Old Man competition has been configured yet.',
                    'warning'
                )
            else:
                flash(
                    'Wise Old Man competition progress refreshed: '
                    f'{result["metrics_processed"]} metric(s), '
                    f'{result["players_processed"]} player update(s), '
                    f'{len(result["tiles_completed"])} tile completion(s).',
                    'success'
                )

            if result["errors"]:
                flash(
                    'Wise Old Man refresh finished with '
                    f'{len(result["errors"])} warning(s).',
                    'warning'
                )

            return redirect(
                url_for('admin_routes.bingo_setup')
            )

        evidence_codeword = request.form.get(
            'evidence_codeword',
            evidence_codeword
        ).strip()

        if action == 'set_default_hidden_tile_message':
            if not current_user.is_organiser:
                abort(403)

            database.set_default_hidden_tile_message(
                request.form.get("default_hidden_tile_message", "")
            )
            flash('Default hidden-tile message saved.', 'success')
            return redirect(url_for("admin_routes.bingo_setup"))

        if action == 'set_lifecycle_ready':
            if not current_user.is_organiser:
                abort(403)

            ready_value = (
                request.form.get(
                    'lifecycle_ready',
                    ''
                ).strip().lower() == 'true'
            )

            if ready_value and not database.get_wom_competition_id():
                flash(
                    'Import a WOM competition before marking Bingo as ready.',
                    'danger'
                )
            else:
                database.set_bingo_lifecycle_ready(ready_value)

                if ready_value:
                    flash(
                        'Bingo lifecycle announcements are now armed. '
                        'Start and end messages can be sent automatically '
                        'when the WOM times are reached.',
                        'success'
                    )
                else:
                    flash(
                        'Bingo lifecycle announcements are no longer armed.',
                        'warning'
                    )

            return redirect(
                url_for('admin_routes.bingo_setup')
            )
        if action == 'reset_bingo_data':
            reset_password = request.form.get(
                'reset_password',
                ''
            )
            reset_competition_id = request.form.get(
                'reset_competition_id',
                ''
            ).strip()
            stored_competition_id = database.get_wom_competition_id()

            if not current_user.is_organiser:
                abort(403)

            if stored_competition_id is None:
                flash(
                    'No Wise Old Man competition is currently configured.',
                    'danger'
                )
            elif not database.check_password(
                current_user.password,
                reset_password
            ):
                flash(
                    'Password confirmation was incorrect.',
                    'danger'
                )
            elif reset_competition_id != str(stored_competition_id):
                flash(
                    'The typed Wise Old Man competition ID did not match '
                    'the current configured competition.',
                    'danger'
                )
            else:
                try:
                    database.reset_bingo_event_data(
                        expected_competition_id=reset_competition_id
                    )
                except ValueError as error:
                    flash(str(error), 'danger')
                else:
                    flash(
                        'Bingo event data has been reset. Player registrations, '
                        'dashboard accounts, Discord and Dink links were kept. '
                        'Teams, team assignments and current event progress '
                        'were cleared.',
                        'success'
                    )

            return redirect(url_for('admin_routes.bingo_setup'))

        try:
            competition = wom.get_competition_details(
                competition_id
            )
        except wom.WiseOldManError as error:
            flash(str(error), 'danger')
            return render_template(
                'admin_templates/bingo_setup.html',
                competition_id=competition_id,
                competition=None,
                teams={},
                participant_count=0,
                conflicts=[],
                import_plan=None,
                evidence_codeword=evidence_codeword,
                default_hidden_tile_message=default_hidden_tile_message,
                recent_wom_refreshes=recent_wom_refreshes,
                lifecycle_status=lifecycle_status
            )

        if competition.get('type') != 'team':
            flash(
                'The selected Wise Old Man competition is not '
                'a team competition.',
                'danger'
            )
            return render_template(
                'admin_templates/bingo_setup.html',
                competition_id=competition_id,
                competition=None,
                teams={},
                participant_count=0,
                conflicts=[],
                import_plan=None,
                evidence_codeword=evidence_codeword,
                default_hidden_tile_message=default_hidden_tile_message,
                recent_wom_refreshes=recent_wom_refreshes,
                lifecycle_status=lifecycle_status
            )

        participations = competition.get(
            'participations'
        ) or []

        for participation in participations:
            team_name = str(
                participation.get('teamName') or ''
            ).strip()

            player = participation.get('player') or {}

            player_name = str(
                player.get('displayName')
                or player.get('username')
                or ''
            ).strip()

            wom_player_id = participation.get('playerId')

            if wom_player_id is None:
                wom_player_id = player.get('id')

            if not team_name or not player_name:
                continue

            teams.setdefault(
                team_name,
                []
            ).append(player_name)

            if wom_player_id is not None:
                wom_player_ids[player_name.lower()] = int(
                    wom_player_id
                )

            participant_count += 1

        if participant_count == 0:
            flash(
                'No valid team participants were found in '
                'this competition.',
                'danger'
            )
            competition = None

        else:
            if evidence_codeword:
                import_plan = database.preview_wom_competition_import(
                    competition_id,
                    teams,
                    evidence_codeword,
                    wom_player_ids,
                    competition_starts_at=competition.get(
                        'startsAt'
                    ),
                    competition_ends_at=competition.get(
                        'endsAt'
                    )
                )

                if import_plan["has_conflicts"]:
                    conflicts = import_plan["conflicts"]

            if action == 'import':
                if not evidence_codeword:
                    flash(
                        'Please enter an evidence codeword before '
                        'confirming the import.',
                        'danger'
                    )
                else:
                    result = database.import_wom_competition(
                        competition_id,
                        teams,
                        evidence_codeword,
                        wom_player_ids,
                        competition_starts_at=competition.get(
                            'startsAt'
                        ),
                        competition_ends_at=competition.get(
                            'endsAt'
                        )
                    )

                    if (
                        result['imported']
                        and str(stored_competition_id or '') != str(competition_id or '')
                    ):
                        database.reset_bingo_lifecycle_readiness()

                    if not result['imported']:
                        conflicts = result['conflicts']

                        flash(
                            'The competition could not be imported '
                            'because some existing players are assigned '
                            'to different teams.',
                            'danger'
                        )
                    else:
                        flash(
                            (
                                'Competition imported successfully. '
                                f"{result['teams_created']} teams created, "
                                f"{result['players_created']} players created "
                                f"and {result['players_reused']} existing "
                                'players reused.'
                            ),
                            'success'
                        )


    # Refresh lifecycle status immediately before rendering, so an import
    # or readiness change made in this request is reflected on the page.
    lifecycle_status = database.get_bingo_lifecycle_status() or {}
    return render_template(
        'admin_templates/bingo_setup.html',
        competition_id=competition_id,
        competition=competition,
        teams=teams,
        participant_count=participant_count,
        conflicts=conflicts,
        import_plan=import_plan,
        evidence_codeword=evidence_codeword,
        default_hidden_tile_message=default_hidden_tile_message,
        recent_wom_refreshes=recent_wom_refreshes,
        lifecycle_status=lifecycle_status
    )





@admin_routes.route('/start_tracking', methods=['GET', 'POST'])
@admin_required
def start_tracking():
    if not current_user.is_admin:
        flash("You do not have permission to access this page.", "danger")
        return redirect(url_for('home'))
    if request.method == 'POST':
        flash("Now tracking user data")
    return render_template('admin_templates/start_tracking.html')


@admin_routes.route('/stop_tracking', methods=['GET', 'POST'])
@admin_required
def stop_tracking():
    if not current_user.is_admin:
        flash("You do not have permission to access this page.", "danger")
        return redirect(url_for('home'))
    if request.method == 'POST':
        flash("No longer tracking user data")
    return render_template('admin_templates/stop_tracking.html')

@admin_routes.route('/hide_board', methods=['GET', 'POST'])
@admin_required
def hide_board():
    if not current_user.is_admin:
        flash("You do not have permission to access this page.", "danger")
        return redirect(url_for('home'))
    if request.method == 'POST':
        flash("Board will now be hidden. Uploading tiles will not change the visibility")
    return render_template('admin_templates/hide_board.html')

@admin_routes.route('/show_board', methods=['GET', 'POST'])
@admin_required
def show_board():
    if not current_user.is_admin:
        flash("You do not have permission to access this page.", "danger")
        return redirect(url_for('home'))
    if request.method == 'POST':
        flash("Board is now being show. Uploading tiles will not change the visibility")
    return render_template('admin_templates/show_board.html')
