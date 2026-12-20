"use client";

import { useId, useState, type ReactNode } from "react";
import type { UseFormRegisterReturn } from "react-hook-form";
import { Eye, EyeOff, LoaderCircle, LockKeyhole, Mail, UserRound } from "lucide-react";
import { Input } from "@/presentation/components/ui/input";
import { useHydrated } from "@/application/hooks/use-hydrated";
import { Button } from "@/presentation/components/ui/button";

const icons = { email: Mail, text: UserRound, password: LockKeyhole };

export function AuthField({
  label,
  type,
  autoComplete,
  registration,
  error,
  placeholder,
  beside,
}: {
  label: string;
  type: keyof typeof icons;
  autoComplete: string;
  registration: UseFormRegisterReturn;
  error?: string;
  placeholder?: string;
  beside?: ReactNode;
}) {
  const id = useId();
  const Icon = icons[type];
  const [visible, setVisible] = useState(false);
  const password = type === "password";
  return (
    <div className="field">
      <div className="field-heading">
        <label htmlFor={id}>{label}</label>
        {beside}
      </div>
      <div className="field-control">
        <Icon aria-hidden="true" className="field-icon size-[17px]" />
        <Input
          {...registration}
          id={id}
          type={password && visible ? "text" : type}
          autoComplete={autoComplete}
          placeholder={placeholder}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : undefined}
          className={password ? "pl-11 pr-12" : "pl-11"}
        />
        {password && (
          <Button
            className="field-reveal"
            size="icon"
            variant="ghost"
            onClick={() => setVisible((shown) => !shown)}
            aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`}
            aria-controls={id}
          >
            {visible ? (
              <EyeOff aria-hidden="true" size={17} />
            ) : (
              <Eye aria-hidden="true" size={17} />
            )}
          </Button>
        )}
      </div>
      {error && (
        <p id={`${id}-error`} className="field-error">
          {error}
        </p>
      )}
    </div>
  );
}

export function Submit({
  children,
  busy,
  disabled = false,
}: {
  children: ReactNode;
  busy: boolean;
  disabled?: boolean;
}) {
  const hydrated = useHydrated();
  return (
    <Button
      type="submit"
      disabled={!hydrated || busy || disabled}
      aria-busy={busy}
      className="w-full"
    >
      {busy && <LoaderCircle aria-hidden="true" className="size-4 motion-safe:animate-spin" />}
      {children}
    </Button>
  );
}
