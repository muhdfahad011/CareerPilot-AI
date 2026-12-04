from sqlalchemy.exc import IntegrityError

import pytest

from backend.app.models.company_board import CompanyBoard


def test_sqlite_foreign_keys_are_enabled(db_session):
    result = db_session.connection().exec_driver_sql(
        "PRAGMA foreign_keys"
    ).scalar()

    assert result == 1


def test_company_board_rejects_nonexistent_company(db_session):
    board = CompanyBoard(
        company_id=999999,
        provider="greenhouse",
        board_identifier="orphan-board",
    )

    db_session.add(board)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()
