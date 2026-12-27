"""The outside review sends only clean code, and only when asked. No test uses the network."""

import json
import os
import shutil
from email.message import Message
from urllib.error import HTTPError

import pytest

from scripts import outside_review as review

KEY = "made-up-value-123"
CLEAN = "diff --git a/x.py b/x.py\n+print('hello')\n"


def refuse_network(*_args):
    raise AssertionError("a request was sent")


def reply(text):
    return {"choices": [{"message": {"content": text}, "finish_reason": "stop"}]}


def run(tmp_path, diff=CLEAN, send=True, key=KEY, post=refuse_network, phase=0, scan=None):
    return review.run_review(
        diff, phase=phase, folder=tmp_path, send=send, api_key=key, post=post,
        scan=scan or (lambda _: None),
    )  # fmt: skip


def test_changes_with_a_secret_are_never_saved_or_sent(tmp_path):
    with pytest.raises(review.ReviewRefused, match="line 2"):
        run(tmp_path, diff="ok\n+CANARY-" + "A1B2C3D4E5F6")
    assert list(tmp_path.iterdir()) == []


def test_code_decorators_are_not_mistaken_for_email_addresses(tmp_path):
    run(tmp_path, diff=CLEAN + "+@pytest.mark.parametrize\n", send=False)


@pytest.mark.parametrize("mark", ["+", "-", " "])
@pytest.mark.parametrize("value", ["alex" + "@gmail.com", "555-555-" + "0100"])
def test_personal_details_are_caught_in_added_removed_and_unchanged_lines(tmp_path, mark, value):
    with pytest.raises(review.ReviewRefused):
        run(tmp_path, diff=f"{CLEAN}{mark}{value}\n", send=False)


def test_default_run_saves_the_bundle_without_sending(tmp_path):
    run(tmp_path, send=False, key=None)
    assert CLEAN in (tmp_path / "phase-0-bundle.md").read_text()


def test_missing_key_empty_or_oversized_changes_are_refused(tmp_path):
    for options in ({"key": None}, {"diff": "  "}, {"diff": "x" * (review.MAX_CHARACTERS + 1)}):
        with pytest.raises(review.ReviewRefused):
            run(tmp_path, **options)


@pytest.mark.parametrize(("phase", "expected"), [(0, 2), (2, 2), (3, 3), (4, 3)])
def test_reviewers_match_the_phase_and_require_zero_retention(tmp_path, phase, expected):
    requests = []

    def post(body, api_key):
        requests.append(body)
        return reply("none found")

    run(tmp_path, phase=phase, post=post)

    assert len({body["model"] for body in requests}) == expected
    for body in requests:
        assert body["provider"] == {"zdr": True, "data_collection": "deny"}
        assert KEY not in json.dumps(body)


def test_fallback_replaces_a_failed_reviewer(tmp_path):
    def post(body, api_key):
        if body["model"] == review.REVIEWERS[0]:
            raise OSError("unavailable")
        return reply("none found")

    saved = run(tmp_path, post=post)
    assert any("deepseek" in path.name for path in saved)


@pytest.mark.parametrize("answer", [{}, reply(""), {"choices": []}])
def test_empty_reply_is_not_a_completed_review(tmp_path, answer):
    with pytest.raises(review.ReviewRefused, match="did not complete"):
        run(tmp_path, post=lambda *_: answer)


def test_cut_off_reply_is_not_a_completed_review(tmp_path):
    partial = {"choices": [{"message": {"content": "partial"}, "finish_reason": "length"}]}
    with pytest.raises(review.ReviewRefused, match="did not complete"):
        run(tmp_path, post=lambda *_: partial)


def test_discarded_reply_reports_the_reason_but_not_its_text(tmp_path, capsys):
    partial = {
        "choices": [{"message": {"content": "partial"}, "finish_reason": "length"}],
        "usage": {"completion_tokens": 64000},
    }
    with pytest.raises(review.ReviewRefused):
        run(tmp_path, post=lambda *_: partial)
    message = capsys.readouterr().err
    assert "length" in message
    assert "64000" in message
    assert "partial" not in message


def test_refused_request_reports_the_status_code_but_not_the_key(tmp_path, capsys):
    def post(body, api_key):
        raise HTTPError(review.ADDRESS, 402, f"no credit for {api_key}", Message(), None)

    with pytest.raises(review.ReviewRefused):
        run(tmp_path, post=post)
    message = capsys.readouterr().err
    assert "402" in message
    assert KEY not in message


def test_requests_leave_room_for_an_answer_after_thinking(tmp_path):
    requests = []

    def post(body, api_key):
        requests.append(body)
        return reply("none found")

    run(tmp_path, post=post)
    for body in requests:
        assert body["reasoning"] == {"effort": "high"}
        assert body["max_tokens"] >= 64_000


def test_a_finished_review_is_kept_when_a_later_one_fails(tmp_path):
    def post(body, api_key):
        if body["model"] == review.REVIEWERS[0]:
            return reply("first review")
        raise OSError("unavailable")

    with pytest.raises(review.ReviewRefused):
        run(tmp_path, post=post)
    assert [p.read_text() for p in tmp_path.glob("phase-0-*-*.md")] == ["first review"]


needs_gitleaks = pytest.mark.skipif(
    shutil.which("gitleaks") is None and "CI" not in os.environ, reason="gitleaks is not installed"
)


@needs_gitleaks
def test_key_known_only_to_gitleaks_is_never_saved_or_sent(tmp_path, capfd):
    key = "AIza" + "SyD4x7Qm2Vb9Lk3Wn8Rt5Yp1Hc6Jf0Gs2Ae"
    for line in (f"+key = '{key}'", f"-key = '{key}'  # gitleaks:allow"):
        with pytest.raises(review.ReviewRefused, match="gitleaks"):
            run(tmp_path, diff=f"{CLEAN}{line}\n", scan=review.scan_with_gitleaks)
    assert list(tmp_path.iterdir()) == []
    assert key not in "".join(capfd.readouterr())


@needs_gitleaks
def test_clean_changes_pass_gitleaks(tmp_path):
    assert run(tmp_path, send=False, scan=review.scan_with_gitleaks)


def test_missing_gitleaks_stops_the_review(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(review.ReviewRefused, match="gitleaks"):
        run(tmp_path, scan=review.scan_with_gitleaks)


def test_exactly_what_is_sent_is_scanned(tmp_path):
    scanned, requests = [], []

    def post(body, api_key):
        requests.append(body)
        return reply("none found")

    run(tmp_path, post=post, scan=scanned.append)
    assert len(scanned) == 1
    for body in requests:
        assert all(message["content"] in scanned[0] for message in body["messages"])


def test_uncommitted_changes_stop_the_review(monkeypatch, capsys):
    monkeypatch.setattr(review, "uncommitted_files", lambda: ["scripts/example.py"])
    monkeypatch.setattr(review.sys, "argv", ["outside_review", "--phase", "0"])
    monkeypatch.setattr(review, "run_review", refuse_network)
    assert review.main() == 1
    assert "scripts/example.py" in capsys.readouterr().err
