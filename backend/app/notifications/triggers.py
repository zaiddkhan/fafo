"""Typed trigger helpers — one per PRD notification, mapping app events to templates.

Each helper builds the correct template id, occurrence-scoped dedupe base, and variables,
then hands off to the fire-and-forget engine. Pass a FastAPI `background_tasks` from a
request handler (so nothing blocks the response); omit it in cron/background contexts to
enqueue synchronously.

Keeping this mapping in one module means the routers stay clean ("notify X happened")
and the dedupe-key conventions live in exactly one place.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.notifications.service import notifications, queue


def _send(background_tasks, **kwargs) -> None:
    if background_tasks is not None:
        queue(background_tasks, **kwargs)
    else:
        notifications.enqueue(**kwargs)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


# --- Social pull (friend nudges) -----------------------------------------------

def nudge_received(background_tasks, *, nudge_id, recipient_uids, sender_name, sender_uid):
    # feed_type/target_id/title let the app deep-link straight to this nudge's
    # feed. For a friend nudge the recipient opens the feed keyed on the *sender*
    # (that's the friend, from the recipient's side), with the sender's name as
    # the header title.
    _send(
        background_tasks,
        template_id="social_pull.nudge_received",
        recipient_uids=recipient_uids,
        variables={"sender_name": sender_name},
        data={
            "nudge_id": nudge_id,
            "feed_type": "friend",
            "target_id": sender_uid,
            "title": sender_name,
        },
        dedupe_base=f"social_pull.nudge_received:{nudge_id}",
    )


def nudge_accepted(background_tasks, *, nudge_id, recipient_uids, friend_name, accepter_uid):
    # Notifies the sender; tapping opens the friend feed keyed on the accepter.
    _send(
        background_tasks,
        template_id="social_pull.nudge_accepted",
        recipient_uids=recipient_uids,
        variables={"friend_name": friend_name},
        data={
            "nudge_id": nudge_id,
            "feed_type": "friend",
            "target_id": accepter_uid,
            "title": friend_name,
        },
        # Occurrence includes the accepting friend so multiple acceptances each notify once.
        dedupe_base=f"social_pull.nudge_accepted:{nudge_id}:{friend_name}",
    )


# --- Group nudges --------------------------------------------------------------

def group_nudge_received(background_tasks, *, nudge_id, group_id, recipient_uids, group_name):
    # A group nudge's feed is keyed on the group id; deep-link straight to it.
    _send(
        background_tasks,
        template_id="groups.group_nudge_received",
        recipient_uids=recipient_uids,
        variables={"group_name": group_name},
        data={
            "nudge_id": nudge_id,
            "group_id": group_id,
            "feed_type": "group",
            "target_id": group_id,
            "title": group_name,
        },
        dedupe_base=f"groups.group_nudge_received:{nudge_id}",
    )


def nudge_reminder(
    background_tasks,
    *,
    nudge_id,
    recipient_uids,
    reminder_count,
    sender_name=None,
    sender_uid=None,
    group_id=None,
    group_name=None,
):
    """The sender re-pinged a still-open nudge. `reminder_count` is part of the
    dedupe base so each reminder is a distinct, deliverable notification (rather
    than collapsing into the original nudge). Group nudges use the dedicated
    reminder template; friend nudges reuse the nudge-received copy.

    feed_type/target_id/title deep-link the tap to the nudge's feed (see
    nudge_received); the friend feed is keyed on the sender.
    """
    if group_id is not None:
        _send(
            background_tasks,
            template_id="groups.reminder_received",
            recipient_uids=recipient_uids,
            variables={"group_name": group_name or "your group"},
            data={
                "nudge_id": nudge_id,
                "group_id": group_id,
                "feed_type": "group",
                "target_id": group_id,
                "title": group_name or "your group",
            },
            dedupe_base=f"groups.reminder_received:{nudge_id}:{reminder_count}",
        )
    else:
        _send(
            background_tasks,
            template_id="social_pull.nudge_received",
            recipient_uids=recipient_uids,
            variables={"sender_name": sender_name or "Someone"},
            data={
                "nudge_id": nudge_id,
                "feed_type": "friend",
                "target_id": sender_uid,
                "title": sender_name or "Someone",
            },
            dedupe_base=f"social_pull.nudge_received:{nudge_id}:reminder:{reminder_count}",
        )


# --- Groups lifecycle ----------------------------------------------------------

def group_invite_received(background_tasks, *, invite_id, group_id, recipient_uid, inviter_name, group_name):
    _send(
        background_tasks,
        template_id="groups.invite_received",
        recipient_uids=[recipient_uid],
        variables={"inviter_name": inviter_name, "group_name": group_name},
        data={"invite_id": invite_id, "group_id": group_id},
        dedupe_base=f"groups.invite_received:{invite_id}",
    )


def group_member_added(background_tasks, *, group_id, recipient_uids, group_name, adder_name, added_at):
    """V3: friends are added to a group directly, no accept step. `added_at`
    scopes the dedupe, so someone removed and added back is told again."""
    _send(
        background_tasks,
        template_id="groups.member_added",
        recipient_uids=recipient_uids,
        variables={"group_name": group_name, "adder_name": adder_name},
        data={"group_id": group_id},
        dedupe_base=f"groups.member_added:{group_id}:{added_at.isoformat()}",
    )


def group_invite_accepted(background_tasks, *, group_id, recipient_uids, member_name, group_name):
    _send(
        background_tasks,
        template_id="groups.invite_accepted",
        recipient_uids=recipient_uids,
        variables={"member_name": member_name, "group_name": group_name},
        data={"group_id": group_id},
        dedupe_base=f"groups.invite_accepted:{group_id}:{member_name}",
    )


def group_member_removed(background_tasks, *, group_id, recipient_uid, group_name):
    _send(
        background_tasks,
        template_id="groups.member_removed",
        recipient_uids=[recipient_uid],
        variables={"group_name": group_name},
        data={"group_id": group_id},
        dedupe_base=f"groups.member_removed:{group_id}:{recipient_uid}",
    )


def group_dissolved(background_tasks, *, group_id, recipient_uids, group_name):
    _send(
        background_tasks,
        template_id="groups.group_dissolved",
        recipient_uids=recipient_uids,
        variables={"group_name": group_name},
        data={"group_id": group_id},
        dedupe_base=f"groups.group_dissolved:{group_id}",
    )


# --- Map FOMO ------------------------------------------------------------------

def new_event_nearby(background_tasks, *, event_id, recipient_uids, event_title):
    _send(
        background_tasks,
        template_id="map_fomo.new_event_nearby",
        recipient_uids=recipient_uids,
        variables={"event_title": event_title},
        data={"event_id": event_id},
        dedupe_base=f"map_fomo.new_event_nearby:{event_id}",
    )


# --- Event updates -------------------------------------------------------------

def event_edited(background_tasks, *, event_id, recipient_uids, event_title):
    _send(
        background_tasks,
        template_id="event_updates.event_edited",
        recipient_uids=recipient_uids,
        variables={"event_title": event_title},
        data={"event_id": event_id},
        # Cooldown handled by occurrence bucket: at most one edit notice per 10 min.
        dedupe_base=f"event_updates.event_edited:{event_id}:{_edit_bucket()}",
    )


def event_cancelled(background_tasks, *, event_id, recipient_uids, event_title):
    _send(
        background_tasks,
        template_id="event_updates.event_cancelled",
        recipient_uids=recipient_uids,
        variables={"event_title": event_title},
        data={"event_id": event_id},
        dedupe_base=f"event_updates.event_cancelled:{event_id}",
    )


def _edit_bucket() -> str:
    # 10-minute buckets implement the catalog's event_edited cooldown_minutes=10 cheaply.
    now = _now()
    return f"{now.strftime('%Y%m%d%H')}{now.minute // 10}"


# --- Time pressure (event reminders, scheduled at join time) -------------------

# (template_id, timedelta-before-start)
_EVENT_REMINDERS = [
    ("time_pressure.event_24h", timedelta(hours=24)),
    ("time_pressure.event_2h", timedelta(hours=2)),
    ("time_pressure.event_30m", timedelta(minutes=30)),
]


def schedule_event_reminders(*, event_id, uid, event_title, start_dt):
    """Schedule 24h/2h/30m reminders for one joinee. Idempotent per (event, offset, uid).

    Only offsets still in the future are scheduled. Always synchronous-enqueue (no
    background_tasks) — these are future-dated, so nothing is delivered now.
    """
    start = _ensure_utc(start_dt)
    now = _now()
    for template_id, before in _EVENT_REMINDERS:
        send_at = start - before
        if send_at <= now:
            continue
        notifications.enqueue(
            template_id=template_id,
            recipient_uids=[uid],
            variables={"event_title": event_title},
            data={"event_id": event_id},
            dedupe_base=f"{template_id}:{event_id}",
            scheduled_for=send_at,
            deliver_now=False,
        )


def cancel_event_reminders(*, event_id, uid):
    """Best-effort cancel of a joinee's pending event reminders (on unjoin/cancel)."""
    from app.firebase import get_firestore
    from app.notifications import outbox
    from app.notifications.keys import dedupe_key

    db = get_firestore()
    for template_id, _ in _EVENT_REMINDERS:
        key = dedupe_key(f"{template_id}:{event_id}", uid)
        ref = db.collection(outbox.COLLECTION).document(key)
        snap = ref.get()
        if snap.exists and snap.to_dict().get("status") == outbox.PENDING:
            outbox.mark_skipped(db, key, "event_or_join_cancelled")


# --- Friends -------------------------------------------------------------------

def friend_request_received(background_tasks, *, request_id, recipient_uid, requester_uid, requester_name, sent_at):
    # The pair's request id is reused after a decline, so the send time scopes the
    # dedupe: a fresh request after a decline notifies again.
    _send(
        background_tasks,
        template_id="friends.request_received",
        recipient_uids=[recipient_uid],
        variables={"name": requester_name},
        data={"request_id": request_id, "friend_uid": requester_uid},
        dedupe_base=f"friends.request_received:{request_id}:{_ensure_utc(sent_at).isoformat()}",
    )


def friend_request_accepted(background_tasks, *, request_id, recipient_uid, accepter_uid, accepter_name, accepted_at):
    _send(
        background_tasks,
        template_id="friends.request_accepted",
        recipient_uids=[recipient_uid],
        variables={"name": accepter_name},
        data={"request_id": request_id, "friend_uid": accepter_uid},
        dedupe_base=f"friends.request_accepted:{request_id}:{_ensure_utc(accepted_at).isoformat()}",
    )


def friend_added_by_code(background_tasks, *, recipient_uid, friend_uid, friend_name, added_at):
    _send(
        background_tasks,
        template_id="friends.added_by_code",
        recipient_uids=[recipient_uid],
        variables={"name": friend_name},
        data={"friend_uid": friend_uid},
        dedupe_base=f"friends.added_by_code:{friend_uid}:{_ensure_utc(added_at).isoformat()}",
    )


def friend_went_free(background_tasks, *, uid, name, friend_uids, free_since):
    if not friend_uids:
        return
    _send(
        background_tasks,
        template_id="friends.went_free",
        recipient_uids=friend_uids,
        variables={"name": name},
        data={"friend_uid": uid},
        dedupe_base=f"friends.went_free:{uid}:{_session_stamp(free_since)}",
    )


def _session_stamp(free_since: datetime) -> str:
    # Microseconds (what Firestore keeps), so a cancel after a round-trip rebuilds
    # the same key and two sessions a moment apart never collide.
    return _ensure_utc(free_since).strftime("%Y%m%d%H%M%S%f")


def _free_expired_base(free_since: datetime) -> str:
    return f"friends.free_expired:{_session_stamp(free_since)}"


def schedule_free_expired(*, uid, free_since, free_until):
    """Queue the "you're off free" push for when the status lapses. Scoped to this
    free session, so turning free off and on again queues a new one."""
    notifications.enqueue(
        template_id="friends.free_expired",
        recipient_uids=[uid],
        variables={},
        data={"free_expired": "1"},
        dedupe_base=_free_expired_base(free_since),
        scheduled_for=_ensure_utc(free_until),
        deliver_now=False,
    )


def cancel_free_expired(*, uid, free_since):
    """The user turned free off themselves: drop the pending expiry push."""
    from app.firebase import get_firestore
    from app.notifications import outbox
    from app.notifications.keys import dedupe_key

    db = get_firestore()
    key = dedupe_key(_free_expired_base(free_since), uid)
    snap = db.collection(outbox.COLLECTION).document(key).get()
    if snap.exists and snap.to_dict().get("status") == outbox.PENDING:
        outbox.mark_skipped(db, key, "free_turned_off")
