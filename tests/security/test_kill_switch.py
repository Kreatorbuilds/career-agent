"""External actions are refused unless the switch is clearly off."""

import pytest

from career_agent.safety.kill_switch import KillSwitch, KillSwitchOn


@pytest.fixture
def switch(tmp_path):
    return KillSwitch(tmp_path / "kill-switch")


def test_missing_file_counts_as_on(switch):
    with pytest.raises(KillSwitchOn):
        switch.require_off()


def test_off_allows_and_on_refuses(switch):
    switch.turn_off()
    switch.require_off()
    switch.turn_on()
    with pytest.raises(KillSwitchOn):
        switch.require_off()


@pytest.mark.parametrize("content", [b"", b"OFF?", b"on", b"off\nextra", b"\xff\xfe"])
def test_unclear_content_counts_as_on(switch, content):
    switch.path.write_bytes(content)
    assert switch.is_on()


def test_unreadable_file_counts_as_on(switch):
    switch.path.mkdir()
    assert switch.is_on()
