"""Changes to the activity log are detected."""

import sqlite3

import pytest

from career_agent.audit.log import AuditLog


@pytest.fixture
def connection():
    link = sqlite3.connect(":memory:")
    yield link
    link.close()


@pytest.fixture
def log(connection):
    log = AuditLog(connection)
    for number in range(3):
        log.append(actor="test", action="submit", target=f"job-{number}", result="refused")
    return log


def tamper(connection, statement):
    connection.execute("DROP TRIGGER audit_log_no_update")
    connection.execute("DROP TRIGGER audit_log_no_delete")
    connection.execute(statement)


def test_untouched_log_is_valid(log):
    assert log.first_invalid_row() is None
    assert log.count() == 3


def test_rows_cannot_be_edited_or_deleted_normally(connection, log):
    for statement in ("UPDATE audit_log SET result = 'ok'", "DELETE FROM audit_log"):
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(statement)


@pytest.mark.parametrize("column", ["at", "actor", "action", "target", "result"])
def test_edited_row_is_detected(connection, log, column):
    tamper(connection, f"UPDATE audit_log SET {column} = 'changed' WHERE id = 2")
    assert log.first_invalid_row() == 2


def test_removed_row_is_detected(connection, log):
    tamper(connection, "DELETE FROM audit_log WHERE id = 2")
    assert log.first_invalid_row() == 3


def test_text_cannot_be_shifted_between_columns(connection):
    first, second = AuditLog(connection), sqlite3.connect(":memory:")
    try:
        other = AuditLog(second)
        now = "2030-01-01T00:00:00+00:00"
        one = first.append(actor="ab", action="c", target="t", result="r", at=now)
        two = other.append(actor="a", action="bc", target="t", result="r", at=now)
        assert one != two
    finally:
        second.close()
