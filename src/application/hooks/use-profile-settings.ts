"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { profileSchema } from "@/domain/schemas/auth";
import { authRequest, failureMessage } from "@/infrastructure/api/auth-client";

export function useProfileSettings(name: string) {
  const router = useRouter();
  const [feedback, setFeedback] = useState<{ tone: "success" | "error"; message: string }>();
  const form = useForm({ resolver: zodResolver(profileSchema), defaultValues: { fullName: name } });
  const submit = form.handleSubmit(async (inputs) => {
    setFeedback(undefined);
    const result = await authRequest("profile", inputs);
    if (!result.ok) {
      setFeedback({ tone: "error", message: failureMessage(result) });
      return;
    }
    form.reset(inputs);
    setFeedback({ tone: "success", message: "Profile saved." });
    router.refresh();
  });
  return { form, submit, feedback, clearFeedback: () => setFeedback(undefined) };
}
