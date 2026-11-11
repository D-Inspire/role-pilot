"""Real (never AI-generated), openly licensed photos on posts: selection, approval binding, publishing."""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import httpx
import pytest
from sqlalchemy import select

from app.integrations.sandbox import SANDBOX
from app.media import images
from app.models.content import Draft
from app.models.publishing import ConnectedAccount, PublishingJob
from tests.test_policy_publishing import approve, connect, make_draft


@pytest.fixture(autouse=True)
def _real_network_off() -> Iterator[None]:
    images.clear_cache()
    yield
    images.transport = None
    images.clear_cache()


def _pick(client, auth, draft, photo_id):
    r = client.put(f"/api/v1/drafts/{draft['id']}/image", headers=auth, json={"provider": "fixture", "id": photo_id})
    assert r.status_code == 200, r.text
    return r.json()


def _publish(client, auth, draft, acct):
    assert approve(client, auth, draft, acct["id"]).status_code == 200
    s = client.post(f"/api/v1/drafts/{draft['id']}/schedule", headers=auth, json={"connected_account_id": acct["id"]})
    assert s.status_code == 200, s.text
    return s.json()["job"]


# ------------------------------------------------------------------------- photo search ---
def test_openverse_requests_commercial_photos_and_drops_ai_images(monkeypatch):
    monkeypatch.setenv("IMAGE_PROVIDERS", "openverse")
    from app.core.config import get_settings

    get_settings.cache_clear()
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"results": [
            {"id": "ai1", "title": "Robot portrait", "url": "https://live.staticflickr.com/a.jpg",
             "foreign_landing_url": "https://flickr.com/a", "license": "by", "tags": [{"name": "midjourney"}]},
            {"id": "plain-http", "title": "Python laptop", "url": "http://insecure.example/p.jpg",
             "foreign_landing_url": "https://example.org/p", "license": "cc0"},
            {"id": "ok1", "title": "Python conference stage", "url": "https://upload.wikimedia.org/p.jpg",
             "foreign_landing_url": "https://commons.wikimedia.org/p", "creator": "Jane Doe", "license": "by",
             "license_url": "https://creativecommons.org/licenses/by/4.0/", "source": "wikimedia", "width": 1600,
             "tags": [{"name": "python"}]},
        ]})

    images.transport = httpx.MockTransport(handler)
    try:
        found = images.search("python conference")
    finally:
        get_settings.cache_clear()
    params = seen[0].url.params
    assert params["license_type"] == "commercial" and params["category"] == "photograph"
    assert [p.id for p in found] == ["ok1"]  # AI-tagged and non-https results are dropped
    photo = found[0]
    assert photo.requires_attribution
    assert photo.credit == 'Photo: "Python conference stage" by Jane Doe, CC BY via Wikimedia'


def _photo(title: str, tags: list[str], lic: str = "cc0") -> images.Photo:
    return images.Photo(provider="openverse", id=title, title=title, image_url=f"https://x.org/{len(title)}.jpg",
                        thumbnail_url="https://x.org/t.jpg", page_url="https://x.org/p", creator=None, license=lic,
                        license_url=None, source="Flickr", width=1200, tags=tags)


def test_ambiguous_words_never_pick_unrelated_photos():
    """Regressions seen against live Openverse data: 'REST' → a relaxation selfie, 'security' → a politician."""
    topic = images.topic_query("Designing idempotent REST APIs with FastAPI", "")
    selfie = _photo("Selfie #avantgarde style", ["conference", "relaxation", "rest"])
    assert not images.fits_term(selfie, "rest", topic, searched_with_context=True)
    politician = _photo("President met with National Security Adviser", ["president"])
    assert not images.fits_term(politician, "security", "zero trust security small", searched_with_context=False)
    snake = _photo("Python", ["snake", "reptile", "zoo"])
    assert not images.fits_term(snake, "python", "python packaging practical", searched_with_context=False)
    event = _photo("PyCon_20220916", ["conference", "programming", "events"])
    assert images.fits_term(event, "python", "python packaging practical", searched_with_context=True)


def test_search_plan_prefers_named_technologies_and_conference_photos():
    assert images.topic_terms("Designing idempotent REST APIs with FastAPI and PostgreSQL", "Backend") == \
        ["rest", "apis", "fastapi"]
    assert images.topic_terms("Lessons from running a developer conference", "Community") == ["developer", "conference"]
    assert images.search_plan("Kubernetes for startups", "")[:2] == [("kubernetes conference", True),
                                                                     ("kubernetes", False)]


def test_irrelevant_topics_stay_text_only_with_a_reason():
    result = images.auto_image("Quarterly gardening checklist", "Hobbies", "linkedin")
    assert result["status"] == "none" and "No relevant real photo" in result["reason"]


def test_x_only_gets_photos_that_need_no_credit():
    li = images.auto_image("Python security tooling", "", "linkedin")
    x = images.auto_image("Python security tooling", "", "x")
    assert li["status"] == "attached" and li["id"] == "fx-python" and li["requires_attribution"]
    assert x["status"] == "attached" and x["id"] == "fx-security" and not x["requires_attribution"]


def test_ai_generated_fixture_is_never_offered():
    assert all(p.id != "fx-art" for p in images.search("ai agents automation llm"))
    assert images.get("fixture", "fx-art") is None


# ------------------------------------------------------------------------- drafts & approval ---
def test_new_drafts_come_with_a_relevant_real_photo(client, auth):
    d = make_draft(client, auth)
    img = d["image"]
    assert img["status"] == "attached" and img["provider"] == "fixture" and img["selected"] == "auto"
    assert img["credit"] and img["page_url"].startswith("https://")
    opts = client.get(f"/api/v1/drafts/{d['id']}/image/options", headers=auth, params={"q": "ai agents"}).json()
    assert opts["options"] and all(o["id"] != "fx-art" for o in opts["options"])


def test_changing_or_removing_the_photo_needs_a_fresh_approval(client, auth):
    acct = connect(client, auth)
    d = make_draft(client, auth)
    assert approve(client, auth, d, acct["id"]).status_code == 200
    other = "fx-security" if d["image"].get("id") != "fx-security" else "fx-python"
    changed = _pick(client, auth, d, other)
    assert changed["revision_number"] == d["revision_number"] + 1
    assert changed["valid_approval_id"] is None and changed["status"] == "needs_review"
    assert changed["image"]["id"] == other and changed["image"]["selected"] == "user"
    removed = client.delete(f"/api/v1/drafts/{d['id']}/image", headers=auth).json()
    assert removed["image"]["status"] == "none" and removed["revision_number"] == changed["revision_number"] + 1


def test_photo_choice_is_validated_on_the_server(client, auth):
    d = make_draft(client, auth, "x")
    r = client.put(f"/api/v1/drafts/{d['id']}/image", headers=auth, json={"provider": "fixture", "id": "nope"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "image_not_found"
    r = client.put(f"/api/v1/drafts/{d['id']}/image", headers=auth, json={"provider": "fixture", "id": "fx-python"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "image_needs_credit"  # CC BY can't go on X
    r = client.put(f"/api/v1/drafts/{d['id']}/image", headers=auth, json={"provider": "fixture", "id": "fx-art"})
    assert r.status_code == 422  # AI-generated images can't be attached even by id


def test_manual_copy_includes_the_photo_and_credit(client, auth):
    d = _pick(client, auth, make_draft(client, auth), "fx-python")
    mc = client.get(f"/api/v1/drafts/{d['id']}/manual-copy", headers=auth).json()
    assert mc["image"]["page_url"].endswith("fx-python") and mc["image"]["requires_attribution"]
    assert mc["text"].endswith(mc["image"]["credit"])


# ------------------------------------------------------------------------- publishing ---
@pytest.mark.parametrize(("platform", "photo"), [("linkedin", "fx-python"), ("facebook", "fx-python"),
                                                 ("x", "fx-security")])
def test_photo_is_published_with_the_post(client, auth, platform, photo):
    acct = connect(client, auth, platform)
    d = _pick(client, auth, make_draft(client, auth, platform), photo)
    job = _publish(client, auth, d, acct)
    assert client.get("/api/v1/publishing/jobs", headers=auth).json()[0]["status"] == "published", job
    post = SANDBOX.posts[platform][0]
    assert post["media"]  # LinkedIn image URN, Facebook photo URL or X media id
    if platform != "x":
        assert post["text"].endswith(d["image"]["credit"])  # CC BY requires the credit line
    else:
        assert "Photo:" not in post["text"]  # X only carries credit-free photos


def test_x_connection_without_photo_permission_is_blocked_not_sent_text_only(client, auth, db):
    acct = connect(client, auth, "x")
    row = db.get(ConnectedAccount, uuid.UUID(acct["id"]))
    row.granted_permissions = [p for p in row.granted_permissions if p != "media.write"]
    db.commit()
    d = _pick(client, auth, make_draft(client, auth, "x"), "fx-security")
    job = _publish(client, auth, d, acct)
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    db.refresh(j)
    assert j.last_error_code == "media_permission_missing" and not SANDBOX.posts["x"]


def test_unreachable_photo_fails_safely_before_anything_is_posted(client, auth, db):
    acct = connect(client, auth)
    d = _pick(client, auth, make_draft(client, auth), "fx-python")
    row = db.scalar(select(Draft).where(Draft.id == uuid.UUID(d["id"])))
    row.image = {**row.image, "image_url": "https://gone.example.org/missing.jpg"}  # same photo id, so same hash
    db.commit()
    job = _publish(client, auth, d, acct)
    j = db.get(PublishingJob, uuid.UUID(job["id"]))
    db.refresh(j)
    assert j.last_error_code == "image_unavailable" and not SANDBOX.posts["linkedin"]


# ------------------------------------------------------------------------- resilience ---
def _openverse_only(monkeypatch):
    monkeypatch.setenv("IMAGE_PROVIDERS", "openverse")
    from app.core.config import get_settings

    get_settings.cache_clear()
    return get_settings


def test_photo_outage_stops_after_one_request_and_is_not_cached(monkeypatch):
    """A throttled/down photo service must not stall drafting or hide photos for an hour afterwards."""
    get_settings = _openverse_only(monkeypatch)
    calls: list[str] = []

    def throttled(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.params["q"])
        return httpx.Response(429, json={"detail": "throttled"})

    images.transport = httpx.MockTransport(throttled)
    try:
        result = images.auto_image("Kubernetes cost optimisation for startups", "Cloud", "linkedin")
        assert result["status"] == "none" and "unavailable" in result["reason"]
        assert len(calls) == 1  # no retrying the remaining search-plan queries against a failing service
        images.auto_image("Kubernetes cost optimisation for startups", "Cloud", "linkedin")
        assert len(calls) == 2  # the outage was not cached as "no photos"
    finally:
        get_settings.cache_clear()


def test_slow_photo_service_cannot_stall_drafting(monkeypatch):
    get_settings = _openverse_only(monkeypatch)
    clock = iter(range(0, 1000, 5))  # every search "takes" 5 seconds
    monkeypatch.setattr(images.time, "monotonic", lambda: float(next(clock)))
    calls: list[str] = []

    def empty(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.params["q"])
        return httpx.Response(200, json={"results": []})

    images.transport = httpx.MockTransport(empty)
    try:
        result = images.auto_image("Kubernetes cost optimisation for startups", "Cloud", "linkedin")
    finally:
        get_settings.cache_clear()
    assert result["status"] == "none" and "took too long" in result["reason"]
    assert len(calls) < len(images.search_plan("Kubernetes cost optimisation for startups", "Cloud"))
