"""'I'm free' self-expiry + friend alerts, and friend request pushes."""

from datetime import datetime, timedelta, timezone

import pytest

from app.free_status import is_free
from app.notifications import outbox
from app.routers import friends, users
from app.schemas import FreeStatusRequest, FriendRequestCreateRequest

UTC = timezone.utc


@pytest.fixture
def api_db(db, monkeypatch):
    monkeypatch.setattr(users, "get_firestore", lambda: db)
    monkeypatch.setattr(friends, "get_firestore", lambda: db)
    # Decorated at import, so unwrap it to run against the fake transaction.
    monkeypatch.setattr(friends, "_accept_request_txn", friends._accept_request_txn.to_wrap)
    return db


def _user(db, uid, name, **extra):
    db.collection("users").document(uid).set({"display_name": name, "username": uid, "phone": "", "onboarding_complete": True, **extra})
    db.collection("users").document(uid).collection("devices").document(f"tok-{uid}").set({"token": f"tok-{uid}", "platform": "ios"})


def _befriend(db, a, b):
    now = datetime.now(UTC)
    db.collection("users").document(a).collection("friends").document(b).set({"uid": b, "friends_since": now})
    db.collection("users").document(b).collection("friends").document(a).set({"uid": a, "friends_since": now})


def _outbox(db, template_id):
    return [d.to_dict() for d in db.collection(outbox.COLLECTION).stream() if d.to_dict()["template_id"] == template_id]


def test_free_lapses_after_an_hour():
    now = datetime.now(UTC)
    assert is_free({"free_now": True, "free_until": now + timedelta(minutes=1)})
    assert not is_free({"free_now": True, "free_until": now - timedelta(seconds=1)})
    # Docs from before the expiry existed lapse an hour after free_since.
    assert is_free({"free_now": True, "free_since": now - timedelta(minutes=59)})
    assert not is_free({"free_now": True, "free_since": now - timedelta(minutes=61)})
    assert not is_free({"free_now": True})
    assert not is_free({"free_now": False, "free_until": now + timedelta(hours=1)})


def test_going_free_alerts_friends_and_schedules_expiry(api_db, captured_fcm):
    _user(api_db, "a", "Maya")
    _user(api_db, "b", "Ravi")
    _user(api_db, "c", "Stranger")
    _befriend(api_db, "a", "b")

    profile = users.set_free_status(FreeStatusRequest(free=True), None, {"uid": "a"})
    assert profile.free_now is True
    assert profile.free_until is not None

    sent = [c for c in captured_fcm["calls"] if c["data"]["template_id"] == "friends.went_free"]
    assert [c["tokens"] for c in sent] == [["tok-b"]]
    assert sent[0]["title"] == "Maya is free"

    expiry = _outbox(api_db, "friends.free_expired")
    assert len(expiry) == 1 and expiry[0]["status"] == outbox.PENDING
    assert expiry[0]["recipient_uid"] == "a"
    assert expiry[0]["scheduled_for"] > datetime.now(UTC) + timedelta(minutes=59)


def test_turning_free_off_cancels_the_expiry_push(api_db, captured_fcm):
    _user(api_db, "a", "Maya")
    users.set_free_status(FreeStatusRequest(free=True), None, {"uid": "a"})
    profile = users.set_free_status(FreeStatusRequest(free=False), None, {"uid": "a"})
    assert profile.free_now is False
    assert [e["status"] for e in _outbox(api_db, "friends.free_expired")] == [outbox.SKIPPED]


def test_toggling_free_again_does_not_re_alert_friends(api_db, captured_fcm):
    _user(api_db, "a", "Maya")
    _user(api_db, "b", "Ravi")
    _befriend(api_db, "a", "b")
    users.set_free_status(FreeStatusRequest(free=True), None, {"uid": "a"})
    users.set_free_status(FreeStatusRequest(free=False), None, {"uid": "a"})
    users.set_free_status(FreeStatusRequest(free=True), None, {"uid": "a"})
    sent = [c for c in captured_fcm["calls"] if c["data"]["template_id"] == "friends.went_free"]
    assert len(sent) == 1
    # Each free session still gets its own expiry push.
    assert sorted(e["status"] for e in _outbox(api_db, "friends.free_expired")) == [outbox.PENDING, outbox.SKIPPED]


def test_expired_free_reads_as_off(api_db):
    _user(api_db, "a", "Maya", free_now=True, free_since=datetime.now(UTC) - timedelta(hours=2), free_until=datetime.now(UTC) - timedelta(hours=1))
    assert users.get_me({"uid": "a"}).free_now is False


def test_friend_request_and_accept_push(api_db, captured_fcm, monkeypatch):
    _user(api_db, "a", "Maya")
    _user(api_db, "b", "Ravi")
    monkeypatch.setattr(friends, "SERVER_TIMESTAMP", datetime.now(UTC))

    req = friends.send_friend_request(FriendRequestCreateRequest(recipient_uid="b"), None, {"uid": "a"})
    received = [c for c in captured_fcm["calls"] if c["data"]["template_id"] == "friends.request_received"]
    assert [c["tokens"] for c in received] == [["tok-b"]]
    assert received[0]["title"] == "Maya wants to be friends"

    friends.accept_request(req.id, None, {"uid": "b"})
    accepted = [c for c in captured_fcm["calls"] if c["data"]["template_id"] == "friends.request_accepted"]
    assert [c["tokens"] for c in accepted] == [["tok-a"]]
    assert accepted[0]["title"] == "Ravi accepted your request"
