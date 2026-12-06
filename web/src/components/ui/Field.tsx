import { forwardRef, useId, useState } from "react";
import { FiEye, FiEyeOff } from "react-icons/fi";

const control =
  "w-full rounded-md border border-border-strong bg-surface px-3 py-2 text-md text-text placeholder:text-text-muted " +
  "disabled:bg-surface-muted";

type Wrap = { label: string; hint?: string; error?: string };

function FieldShell({ id, label, hint, error, children }: Wrap & { id: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-text">{label}</label>
      {children}
      {hint && !error && <p id={`${id}-hint`} className="text-xs text-text-muted">{hint}</p>}
      {error && <p id={`${id}-error`} role="alert" className="text-xs text-danger-text">{error}</p>}
    </div>
  );
}

export const Input = forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement> & Wrap>(
  function Input({ label, hint, error, id, ...rest }, ref) {
    const auto = useId();
    const fid = id ?? auto;
    return (
      <FieldShell id={fid} label={label} hint={hint} error={error}>
        <input ref={ref} id={fid} aria-invalid={!!error || undefined}
          aria-describedby={error ? `${fid}-error` : hint ? `${fid}-hint` : undefined} className={control} {...rest} />
      </FieldShell>
    );
  });

/** Password field with a show/hide toggle. The toggle is a real button, so it's keyboard- and screen-reader-accessible. */
export const PasswordInput = forwardRef<HTMLInputElement, Omit<React.InputHTMLAttributes<HTMLInputElement>, "type"> & Wrap>(
  function PasswordInput({ label, hint, error, id, ...rest }, ref) {
    const auto = useId();
    const fid = id ?? auto;
    const [visible, setVisible] = useState(false);
    return (
      <FieldShell id={fid} label={label} hint={hint} error={error}>
        <div className="relative">
          <input ref={ref} id={fid} type={visible ? "text" : "password"} aria-invalid={!!error || undefined}
            aria-describedby={error ? `${fid}-error` : hint ? `${fid}-hint` : undefined} className={`${control} pr-11`} {...rest} />
          <button type="button" onClick={() => setVisible((v) => !v)} aria-pressed={visible}
            aria-label={visible ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
            className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-text-muted hover:text-text">
            {visible ? <FiEyeOff aria-hidden="true" /> : <FiEye aria-hidden="true" />}
          </button>
        </div>
      </FieldShell>
    );
  });

export const Textarea =forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement> & Wrap>(
  function Textarea({ label, hint, error, id, className = "", ...rest }, ref) {
    const auto = useId();
    const fid = id ?? auto;
    return (
      <FieldShell id={fid} label={label} hint={hint} error={error}>
        <textarea ref={ref} id={fid} aria-invalid={!!error || undefined}
          aria-describedby={error ? `${fid}-error` : hint ? `${fid}-hint` : undefined}
          className={`${control} leading-relaxed ${className}`} {...rest} />
      </FieldShell>
    );
  });

export const Select = forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement> & Wrap & {
  options: { value: string; label: string }[];
}>(function Select({ label, hint, error, id, options, ...rest }, ref) {
  const auto = useId();
  const fid = id ?? auto;
  return (
    <FieldShell id={fid} label={label} hint={hint} error={error}>
      <select ref={ref} id={fid} aria-invalid={!!error || undefined} className={control} {...rest}>
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </FieldShell>
  );
});

export function Checkbox({ label, hint, ...rest }: React.InputHTMLAttributes<HTMLInputElement> & { label: string;
  hint?: string }) {
  const id = useId();
  return (
    <div className="flex items-start gap-2">
      <input id={id} type="checkbox" className="mt-1 h-4 w-4 accent-primary" {...rest} />
      <label htmlFor={id} className="text-sm text-text">
        {label}
        {hint && <span className="block text-xs text-text-muted">{hint}</span>}
      </label>
    </div>
  );
}
