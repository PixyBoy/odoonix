from __future__ import annotations

from unittest.mock import Mock

import pytest

from odoo_sync.infrastructure.database.exceptions import TransactionStateError
from odoo_sync.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork

pytestmark = pytest.mark.unit


def test_session_created_on_enter_and_repositories_share_it() -> None:
    session = Mock()
    factory = Mock(return_value=session)

    with SqlAlchemyUnitOfWork(factory) as uow:
        assert factory.call_count == 1
        assert uow.contacts.session is session
        assert uow.products.session is session
        assert uow.sale_orders.session is session
        assert uow.sale_order_lines.session is session
        assert uow.sync_runs.session is session
        assert uow.sync_logs.session is session

    session.close.assert_called_once()


def test_explicit_commit() -> None:
    session = Mock()
    session.in_transaction.return_value = False
    with SqlAlchemyUnitOfWork(Mock(return_value=session)) as uow:
        uow.commit()

    session.commit.assert_called_once()
    session.rollback.assert_not_called()
    session.close.assert_called_once()


def test_explicit_rollback() -> None:
    session = Mock()
    session.in_transaction.return_value = False
    with SqlAlchemyUnitOfWork(Mock(return_value=session)) as uow:
        uow.rollback()
        uow.commit()

    session.rollback.assert_called_once()
    session.commit.assert_called_once()


def test_automatic_rollback_without_commit() -> None:
    session = Mock()
    with SqlAlchemyUnitOfWork(Mock(return_value=session)):
        pass

    session.rollback.assert_called_once()
    session.close.assert_called_once()


def test_automatic_rollback_on_exception_and_reraise() -> None:
    session = Mock()

    with pytest.raises(ValueError, match="boom"), SqlAlchemyUnitOfWork(Mock(return_value=session)):
        raise ValueError("boom")

    session.rollback.assert_called_once()
    session.close.assert_called_once()


def test_double_enter_is_rejected() -> None:
    uow = SqlAlchemyUnitOfWork(Mock(return_value=Mock()))
    with uow:
        pass

    with pytest.raises(TransactionStateError), uow:
        pass


def test_commit_before_enter_and_after_close_are_rejected() -> None:
    uow = SqlAlchemyUnitOfWork(Mock(return_value=Mock()))
    with pytest.raises(TransactionStateError):
        uow.commit()

    with uow:
        pass

    with pytest.raises(TransactionStateError):
        uow.commit()


def test_repository_access_before_enter_is_rejected() -> None:
    uow = SqlAlchemyUnitOfWork(Mock(return_value=Mock()))

    with pytest.raises(TransactionStateError):
        _ = uow.contacts


def test_exit_rolls_back_work_started_after_commit() -> None:
    session = Mock()
    session.in_transaction.return_value = True

    with SqlAlchemyUnitOfWork(Mock(return_value=session)) as uow:
        uow.commit()

    session.rollback.assert_called_once()
