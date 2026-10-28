import { forwardRef } from "react";

type Variant = "primary" | "secondary" | "quiet" | "danger";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-primary text-on-primary hover:bg-primary-hover",
  secondary: "border border-primary/50 bg-primary-soft text-text hover:border-primary",
  quiet: "text-primary hover:bg-surface-muted",
  // Destructive: danger text on dangerSoft — never a bright solid red (§D.3.7).
  danger: "border border-danger/40 bg-danger-soft text-danger-text hover:border-danger",
};

export type ButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  size?: "sm" | "md";
  loading?: boolean;
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", size = "md", loading, disabled, className = "", children, ...rest }, ref) {
  const sizing = size === "sm" ? "min-h-9 px-3 text-sm" : "min-h-11 px-4 text-sm";
  return (
    <button ref={ref} disabled={disabled || loading} aria-busy={loading || undefined}
      className={`inline-flex items-center justify-center gap-2 rounded-md font-medium transition-colors duration-fast
        disabled:cursor-not-allowed disabled:opacity-50 ${sizing} ${VARIANTS[variant]} ${className}`}
      {...rest}>
      {loading && <span className="h-3 w-3 rounded-full border-2 border-current border-r-transparent motion-safe:animate-spin"
        aria-hidden="true" />}
      {children}
    </button>
  );
});
