import { z } from "zod";

const emailProof = z.string().regex(/^[a-zA-Z0-9_-]{12,512}$/);
export const emailLinkSchema = z.object({
  kind: z.literal("otp"),
  token: emailProof,
  purpose: z.enum(["email", "recovery"]),
});

export const fastapiEmailLinkSchema = z.object({
  kind: z.literal("fastapi"),
  token: z.string().regex(/^[A-Za-z0-9_-]{43}$/),
  purpose: z.enum(["email", "recovery"]),
});

export function passwordChecks(value: string) {
  return [
    { label: "At least eight characters", complete: Array.from(value).length >= 8 },
    { label: "At least one letter (A–Z or a–z)", complete: /[A-Za-z]/.test(value) },
    { label: "At least one number (0–9)", complete: /[0-9]/.test(value) },
  ];
}

const email = z
  .string()
  .trim()
  .min(1, "Enter your email address.")
  .email("Enter a valid email address.")
  .max(254)
  .toLowerCase();
const password = z
  .string()
  .max(256, "Use no more than 256 characters.")
  .refine((value) => passwordChecks(value).every((rule) => rule.complete), {
    message: "Use at least eight characters, including a letter and a number.",
  });
const confirmation = z.string().min(1, "Confirm your password.").max(256);

export const signInSchema = z.object({
  email,
  password: z.string().min(1, "Enter your password.").max(256),
  next: z.string().optional(),
});
export const profileSchema = z.object({
  fullName: z
    .string()
    .trim()
    .min(1, "Enter your full name.")
    .max(120, "Use no more than 120 characters.")
    .refine((name) => !/[\r\n\t]/.test(name), "Enter your full name on one line."),
});
export const registerSchema = z
  .object({
    fullName: profileSchema.shape.fullName,
    email,
    password,
    confirmPassword: confirmation,
  })
  .refine((value) => value.password === value.confirmPassword, {
    path: ["confirmPassword"],
    message: "The passwords do not match.",
  });
export const emailSchema = z.object({ email });
export const resetSchema = z
  .object({ password, confirmPassword: confirmation })
  .refine((value) => value.password === value.confirmPassword, {
    path: ["confirmPassword"],
    message: "The passwords do not match.",
  });

const bcryptLength = {
  path: ["password"],
  message: "Use no more than 72 UTF-8 bytes for your password.",
};
const fitsBcrypt = ({ password }: { password: string }) =>
  new TextEncoder().encode(password).length <= 72;

export const fastapiRegisterSchema = registerSchema.refine(fitsBcrypt, bcryptLength);
export const fastapiResetSchema = resetSchema.refine(fitsBcrypt, bcryptLength);
