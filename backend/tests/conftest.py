from collections.abc import Generator

import pytest
from sqlalchemy.orm import Session

from app.core.database import create_db_engine


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_db_engine()
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()
