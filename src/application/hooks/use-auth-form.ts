"use client";

import { useEffect, useState } from "react";
import { useForm, type DefaultValues, type FieldValues } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import type { ZodType } from "zod";
import type { AuthReceipt, Failure } from "@/domain/contracts/auth";
import { authRequest, type AuthOperation } from "@/infrastructure/api/auth-client";

export function useAuthForm<T extends FieldValues>(
  schema: ZodType<T, T>,
  defaults: DefaultValues<T>,
  operation: AuthOperation,
) {
  const form = useForm<T>({ resolver: zodResolver(schema), defaultValues: defaults });
  const [receipt, setReceipt] = useState<AuthReceipt>();
  const [error, setError] = useState<Failure>();
  const [waitMs, setWaitMs] = useState(0);
  const [navigating, setNavigating] = useState(false);

  useEffect(() => {
    if (!waitMs) return;
    const timer = window.setTimeout(() => setWaitMs(0), waitMs);
    return () => window.clearTimeout(timer);
  }, [waitMs]);

  const submit = form.handleSubmit(async (input) => {
    setError(undefined);
    const result = await authRequest(operation, input);
    const wait = result.ok ? result.data.retryAfter : result.retryAfter;
    if (wait) {
      setWaitMs(wait * 1000);
    }
    if (!result.ok) {
      setError(result);
      return;
    }
    setReceipt(result.data);
    if (result.data.destination) {
      setNavigating(true);
      window.location.replace(result.data.destination);
    }
  });

  return {
    form,
    submit,
    receipt,
    error,
    waiting: waitMs > 0,
    busy: navigating || form.formState.isSubmitting,
  };
}
