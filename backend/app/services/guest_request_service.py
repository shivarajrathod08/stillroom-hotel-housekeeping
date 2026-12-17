from dataclasses import dataclass

from pydantic import ValidationError

from app.core.exceptions import (
    AIInterpretationInvalidError,
    AIProviderRateLimitedError,
    AIProviderUnavailableError,
    GuestRequestAlreadyInterpretedError,
    GuestRequestAlreadyReviewedError,
    GuestRequestNotFoundError,
    InvalidClarificationQuestionError,
    InvalidGuestRequestTransitionError,
    RoomNotFoundError,
)
from app.domain.enums import (
    CleaningPreference,
    GuestRequestStatus,
    ReviewDecision,
)
from app.integrations.llm_provider import (
    LLMRateLimitError,
    LLMProvider,
    UnconfiguredLLMProvider,
)
from app.models.guest_request import (
    MAX_CLARIFICATION_QUESTION_LENGTH,
    GuestRequest,
)
from app.models.room import utc_now
from app.repositories.guest_request_repository import GuestRequestRepository
from app.repositories.room_repository import RoomRepository
from app.schemas.guest_request import GuestRequestInterpretation

ALLOWED_DECISION_TRANSITIONS: dict[
    GuestRequestStatus,
    dict[ReviewDecision, GuestRequestStatus],
] = {
    GuestRequestStatus.PENDING_REVIEW: {
        ReviewDecision.APPROVE: GuestRequestStatus.APPROVED,
        ReviewDecision.REJECT: GuestRequestStatus.REJECTED,
        ReviewDecision.NEEDS_CLARIFICATION: GuestRequestStatus.NEEDS_CLARIFICATION,
    },
    GuestRequestStatus.NEEDS_CLARIFICATION: {
        ReviewDecision.APPROVE: GuestRequestStatus.APPROVED,
        ReviewDecision.REJECT: GuestRequestStatus.REJECTED,
    },
}


@dataclass(frozen=True)
class GuestRequestListResult:
    items: list[GuestRequest]
    total: int
    limit: int
    offset: int


class GuestRequestService:
    def __init__(
        self,
        guest_request_repository: GuestRequestRepository,
        room_repository: RoomRepository,
        llm_provider: LLMProvider | None = None,
        confidence_threshold: float = 0.7,
    ) -> None:
        self.guest_request_repository = guest_request_repository
        self.room_repository = room_repository
        self.llm_provider = (
            llm_provider if llm_provider is not None else UnconfiguredLLMProvider()
        )
        self.confidence_threshold = confidence_threshold

    def _persist(self, guest_request: GuestRequest) -> GuestRequest:
        try:
            saved = self.guest_request_repository.save(guest_request)
            self.guest_request_repository.commit()
        except Exception:
            self.guest_request_repository.rollback()
            raise
        return saved

    def create_guest_request(
        self,
        room_id: int,
        original_text: str,
    ) -> GuestRequest:
        room = self.room_repository.get_by_id(room_id)
        if room is None:
            raise RoomNotFoundError(room_id)
        now = utc_now()
        guest_request = GuestRequest(
            room_id=room.id,
            original_text=original_text,
            status=GuestRequestStatus.PENDING_REVIEW,
            interpreted_data=None,
            staff_notes=None,
            reviewed_at=None,
            created_at=now,
            updated_at=now,
        )
        return self._persist(guest_request)

    def list_guest_requests(
        self,
        status: GuestRequestStatus | None = None,
        room_id: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> GuestRequestListResult:
        items, total = self.guest_request_repository.list_filtered(
            status=status,
            room_id=room_id,
            limit=limit,
            offset=offset,
        )
        return GuestRequestListResult(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
        )

    def get_guest_request(self, request_id: int) -> GuestRequest:
        guest_request = self.guest_request_repository.get_by_id(request_id)
        if guest_request is None:
            raise GuestRequestNotFoundError(request_id)
        return guest_request

    def review_guest_request(
        self,
        request_id: int,
        staff_notes: str | None = None,
    ) -> GuestRequest:
        guest_request = self.get_guest_request(request_id)
        if guest_request.status != GuestRequestStatus.PENDING_REVIEW:
            raise GuestRequestAlreadyReviewedError(request_id)
        now = utc_now()
        guest_request.status = GuestRequestStatus.REVIEWED
        guest_request.staff_notes = staff_notes
        guest_request.reviewed_at = now
        guest_request.updated_at = now
        return self._persist(guest_request)

    def decide_guest_request(
        self,
        request_id: int,
        decision: ReviewDecision,
        clarification_question: str | None = None,
        staff_notes: str | None = None,
    ) -> GuestRequest:
        locked_request = self.guest_request_repository.get_by_id_for_update(request_id)
        if locked_request is None:
            self.guest_request_repository.rollback()
            raise GuestRequestNotFoundError(request_id)
        allowed_for_status = ALLOWED_DECISION_TRANSITIONS.get(locked_request.status, {})
        target_status = allowed_for_status.get(decision)
        if target_status is None:
            self.guest_request_repository.rollback()
            raise InvalidGuestRequestTransitionError(
                f"Cannot apply decision {decision.value} to guest request {request_id} in status {locked_request.status.value}."
            )
        normalized_question = (
            clarification_question.strip()
            if clarification_question is not None
            else None
        )
        if decision == ReviewDecision.NEEDS_CLARIFICATION:
            if not normalized_question:
                self.guest_request_repository.rollback()
                raise InvalidClarificationQuestionError(
                    "clarification_question is required when decision is NEEDS_CLARIFICATION."
                )
            if len(normalized_question) > MAX_CLARIFICATION_QUESTION_LENGTH:
                self.guest_request_repository.rollback()
                raise InvalidClarificationQuestionError(
                    f"clarification_question must be at most {MAX_CLARIFICATION_QUESTION_LENGTH} characters."
                )
            locked_request.clarification_question = normalized_question
        now = utc_now()
        locked_request.review_decision = decision
        locked_request.status = target_status
        locked_request.staff_notes = staff_notes
        locked_request.reviewed_at = now
        locked_request.updated_at = now
        return self._persist(locked_request)

    def _invoke_provider(self, original_text: str) -> str:
        try:
            return self.llm_provider.interpret_guest_request(original_text)
        except LLMRateLimitError as exc:
            raise AIProviderRateLimitedError() from exc
        except Exception as exc:
            raise AIProviderUnavailableError() from exc

    def _validate_interpretation(
        self,
        raw_output: str,
    ) -> GuestRequestInterpretation:
        try:
            interpretation = GuestRequestInterpretation.model_validate_json(raw_output)
        except (ValidationError, ValueError) as exc:
            raise AIInterpretationInvalidError() from exc
        return self._apply_clarification_policy(interpretation)

    def _apply_clarification_policy(
        self,
        interpretation: GuestRequestInterpretation,
    ) -> GuestRequestInterpretation:
        needs_clarification = interpretation.needs_clarification
        clarification_reason = (
            interpretation.clarification_reason.strip()
            if interpretation.clarification_reason
            else None
        )
        if (
            interpretation.confidence < self.confidence_threshold
            or interpretation.cleaning_preference == CleaningPreference.UNCLEAR
        ):
            needs_clarification = True
            if not clarification_reason:
                clarification_reason = (
                    "Low interpretation confidence or ambiguous request; staff clarification required."
                )
        elif needs_clarification and not clarification_reason:
            clarification_reason = (
                "Clarification required before acting on guest request."
            )
        return interpretation.model_copy(
            update={
                "needs_clarification": needs_clarification,
                "clarification_reason": clarification_reason,
            }
        )

    def interpret_guest_request(self, request_id: int) -> GuestRequest:
        guest_request = self.get_guest_request(request_id)
        if guest_request.interpreted_data is not None:
            raise GuestRequestAlreadyInterpretedError(request_id)
        raw_output = self._invoke_provider(guest_request.original_text)
        validated = self._validate_interpretation(raw_output)
        locked_request = self.guest_request_repository.get_by_id_for_update(request_id)
        if locked_request is None:
            self.guest_request_repository.rollback()
            raise GuestRequestNotFoundError(request_id)
        if locked_request.interpreted_data is not None:
            self.guest_request_repository.rollback()
            raise GuestRequestAlreadyInterpretedError(request_id)
        locked_request.interpreted_data = validated.model_dump(mode="json")
        locked_request.updated_at = utc_now()
        return self._persist(locked_request)
