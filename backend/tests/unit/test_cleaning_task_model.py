from datetime import datetime, timezone

from app.domain.enums import TaskStatus, TaskType
from app.models.cleaning_task import CleaningTask


def test_task_enums_define_expected_values():
    assert [status.value for status in TaskStatus] == [
        "PENDING",
        "IN_PROGRESS",
        "COMPLETED",
    ]
    assert [task_type.value for task_type in TaskType] == [
        "CHECKOUT_CLEAN",
        "STAYOVER_CLEAN",
        "INSPECTION",
    ]


def test_cleaning_task_entity_holds_required_fields():
    now = datetime.now(timezone.utc)
    task = CleaningTask(
        room_id=1,
        cleaner_id=None,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
        created_at=now,
        updated_at=now,
        completed_at=None,
    )

    assert task.room_id == 1
    assert task.cleaner_id is None
    assert task.task_type == TaskType.CHECKOUT_CLEAN
    assert task.status == TaskStatus.PENDING
    assert task.created_at == now
    assert task.updated_at == now
    assert task.completed_at is None
