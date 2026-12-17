import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from "react";

export type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";
export type ButtonSize = "md" | "lg";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  loadingLabel?: string;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-sr-primary text-sr-primary-text border border-transparent hover:bg-sr-primary-hover disabled:bg-sr-primary/50",
  secondary:
    "bg-sr-surface text-sr-ink border border-sr-border hover:bg-sr-muted disabled:text-sr-subtle disabled:bg-sr-muted/60",
  danger:
    "bg-sr-error-bg text-sr-error-text border border-sr-error-border hover:bg-sr-error-border/30 disabled:opacity-50",
  ghost:
    "bg-transparent text-sr-ink border border-transparent hover:bg-sr-muted disabled:text-sr-subtle",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  md: "min-h-touch px-4 py-2 text-sm",
  lg: "min-h-touch-lg px-5 py-3 text-sm",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  function Button(
    {
      variant = "primary",
      size = "md",
      loading = false,
      loadingLabel,
      disabled = false,
      type = "button",
      className = "",
      children,
      ...rest
    },
    ref
  ) {
    const isDisabled = disabled || loading;

    return (
      <button
        ref={ref}
        type={type}
        disabled={isDisabled}
        aria-busy={loading || undefined}
        className={`inline-flex items-center justify-center gap-2 rounded-sr font-semibold transition-colors disabled:cursor-not-allowed ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`.trim()}
        {...rest}
      >
        {loading && loadingLabel ? loadingLabel : children}
      </button>
    );
  }
);
