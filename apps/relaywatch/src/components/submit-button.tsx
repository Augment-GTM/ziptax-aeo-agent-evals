"use client";

import { useFormStatus } from "react-dom";
import { buttonClasses } from "./ui";

export function SubmitButton({
  children,
  pendingLabel,
  variant = "primary",
  className,
  disabled,
}: {
  children: React.ReactNode;
  pendingLabel?: string;
  variant?: "primary" | "secondary" | "danger";
  className?: string;
  disabled?: boolean;
}) {
  const { pending } = useFormStatus();
  return (
    <button type="submit" disabled={pending || disabled} className={buttonClasses(variant, className)}>
      {pending ? (pendingLabel ?? "Saving…") : children}
    </button>
  );
}
