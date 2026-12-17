import { useState, type FormEvent } from "react";
import { Button } from "../../components/ui/Button";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { FormField } from "../../components/ui/FormField";
import { ApiClientError } from "../../services/apiClient";
import { createGuestRequest } from "../../services/guestRequestService";
import type {
  CreateGuestRequestPayload,
  GuestRequest,
  Room,
} from "../../types/api";

export const MAX_GUEST_REQUEST_LENGTH = 2000;

export interface GuestRequestFormProps {
  rooms: Room[];
  onCreateRequest?: (
    payload: CreateGuestRequestPayload
  ) => Promise<GuestRequest>;
  onCreated: (created: GuestRequest) => Promise<void> | void;
  onCancel: () => void;
}

function toClientError(error: unknown): ApiClientError {
  if (error instanceof ApiClientError) {
    return error;
  }
  return new ApiClientError({
    status: null,
    code: "UNKNOWN_ERROR",
    message: "Unable to save the guest request. Please try again.",
  });
}

export function GuestRequestForm({
  rooms,
  onCreateRequest = createGuestRequest,
  onCreated,
  onCancel,
}: GuestRequestFormProps) {
  const [selectedRoomId, setSelectedRoomId] = useState("");
  const [originalText, setOriginalText] = useState("");
  const [roomError, setRoomError] = useState<string | null>(null);
  const [textError, setTextError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<ApiClientError | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isSubmitting) {
      return;
    }

    const parsedRoomId = Number(selectedRoomId);
    const hasValidRoom =
      selectedRoomId !== "" &&
      Number.isInteger(parsedRoomId) &&
      parsedRoomId > 0 &&
      rooms.some((room) => room.id === parsedRoomId);

    const nextRoomError = hasValidRoom ? null : "Please select a valid room.";
    let nextTextError: string | null = null;
    if (originalText.trim().length === 0) {
      nextTextError = "Guest request message cannot be empty.";
    } else if (originalText.length > MAX_GUEST_REQUEST_LENGTH) {
      nextTextError = `Guest request message must be at most ${MAX_GUEST_REQUEST_LENGTH} characters.`;
    }

    setRoomError(nextRoomError);
    setTextError(nextTextError);
    if (nextRoomError || nextTextError) {
      return;
    }

    setSubmitError(null);
    setIsSubmitting(true);
    try {
      const created = await onCreateRequest({
        room_id: parsedRoomId,
        original_text: originalText,
      });
      setSelectedRoomId("");
      setOriginalText("");
      await onCreated(created);
    } catch (error) {
      setSubmitError(toClientError(error));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form
      noValidate
      onSubmit={(event) => void handleSubmit(event)}
      className="flex flex-col gap-4 rounded-sr border border-sr-border bg-sr-surface p-5"
    >
      <div className="flex items-center justify-between gap-3 border-b border-sr-border pb-3">
        <div>
          <h2 className="font-headline text-lg font-semibold text-sr-ink">
            Submit Guest Request
          </h2>
          <p className="text-xs text-sr-subtle">
            Original guest text is preserved verbatim for review.
          </p>
        </div>
        <Button
          variant="ghost"
          disabled={isSubmitting}
          onClick={onCancel}
          aria-label="Close submission form"
        >
          Cancel
        </Button>
      </div>

      {submitError ? (
        <ErrorBanner
          tone={
            submitError.isTimeout || submitError.isNetworkError
              ? "warning"
              : "error"
          }
          title="Unable to save guest request"
          message={submitError.message}
          code={submitError.code}
        />
      ) : null}

      <FormField
        id="guest-request-room"
        label="Room"
        required
        error={roomError}
      >
        {(controlProps) => (
          <select
            {...controlProps}
            value={selectedRoomId}
            disabled={isSubmitting || rooms.length === 0}
            onChange={(event) => {
              setSelectedRoomId(event.target.value);
              if (roomError) {
                setRoomError(null);
              }
            }}
            className={`min-h-touch w-full rounded-sr border bg-sr-canvas px-3.5 py-2 text-sm text-sr-ink ${
              roomError ? "border-sr-error-text" : "border-sr-border"
            }`}
          >
            <option value="">
              {rooms.length === 0
                ? "No rooms available"
                : "Select room..."}
            </option>
            {rooms.map((room) => (
              <option key={room.id} value={room.id}>
                Room {room.room_number} ({room.status})
              </option>
            ))}
          </select>
        )}
      </FormField>

      <FormField
        id="guest-request-message"
        label="Guest Message"
        required
        hint={`${originalText.length} / ${MAX_GUEST_REQUEST_LENGTH}`}
        error={textError}
      >
        {(controlProps) => (
          <textarea
            {...controlProps}
            rows={4}
            value={originalText}
            disabled={isSubmitting}
            onChange={(event) => {
              setOriginalText(event.target.value);
              if (textError) {
                setTextError(null);
              }
            }}
            placeholder="e.g., Can I have extra towels, and please skip cleaning today."
            className={`w-full rounded-sr border bg-sr-canvas px-3.5 py-2.5 text-sm text-sr-ink placeholder:text-sr-subtle ${
              textError ? "border-sr-error-text" : "border-sr-border"
            }`}
          />
        )}
      </FormField>

      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button
          variant="secondary"
          size="lg"
          disabled={isSubmitting}
          onClick={onCancel}
        >
          Cancel
        </Button>
        <Button
          type="submit"
          variant="primary"
          size="lg"
          disabled={rooms.length === 0}
          loading={isSubmitting}
          loadingLabel="Saving..."
        >
          Save Guest Request
        </Button>
      </div>
    </form>
  );
}
