import type { ReactNode } from "react";

export interface FormControlProps {
  id: string;
  "aria-invalid"?: boolean;
  "aria-describedby"?: string;
}

export interface FormFieldProps {
  id: string;
  label: string;
  required?: boolean;
  hint?: string;
  error?: string | null;
  children: (controlProps: FormControlProps) => ReactNode;
  className?: string;
}

export function FormField({
  id,
  label,
  required = false,
  hint,
  error,
  children,
  className = "",
}: FormFieldProps) {
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;

  return (
    <div className={`flex flex-col gap-1.5 ${className}`.trim()}>
      <div className="flex items-baseline justify-between gap-2">
        <label htmlFor={id} className="text-sm font-semibold text-sr-ink">
          {label}
          {required ? (
            <span aria-hidden="true" className="ml-0.5 text-sr-error-text">
              *
            </span>
          ) : null}
        </label>
        {hint ? (
          <span id={hintId} className="sr-tabular text-xs font-medium text-sr-subtle">
            {hint}
          </span>
        ) : null}
      </div>
      {children({
        id,
        "aria-invalid": error ? true : undefined,
        "aria-describedby": describedBy,
      })}
      {error ? (
        <p id={errorId} className="text-xs font-medium text-sr-error-text">
          {error}
        </p>
      ) : null}
    </div>
  );
}
