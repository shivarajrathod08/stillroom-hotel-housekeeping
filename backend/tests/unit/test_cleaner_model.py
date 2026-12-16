from datetime import datetime, timezone

from app.models.cleaner import Cleaner


def test_cleaner_entity_holds_required_fields():
    now = datetime.now(timezone.utc)
    cleaner = Cleaner(
        name="Elena Navarro",
        active=True,
        created_at=now,
        updated_at=now,
    )

    assert cleaner.name == "Elena Navarro"
    assert cleaner.active is True
    assert cleaner.created_at == now
    assert cleaner.updated_at == now
