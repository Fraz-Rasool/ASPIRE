export type FailureCode =
  | "invalid"
  | "email_domain"
  | "mail_unconfigured"
  | "verification_browser"
  | "missing"
  | "conflict"
  | "active_run"
  | "retention"
  | "credentials"
  | "throttled"
  | "expired"
  | "unavailable"
  | "unauthorized"
  | "offline"
  | "timeout"
  | "server";

export type Failure = { ok: false; code: FailureCode; retryAfter?: number };
export type Success<T> = { ok: true; data: T };
export type Result<T> = Success<T> | Failure;
export const success = <T>(data: T): Success<T> => ({ ok: true, data });
export const failure = (code: FailureCode, retryAfter?: number): Failure => ({
  ok: false,
  code,
  ...(retryAfter === undefined ? {} : { retryAfter }),
});

export type UserIdentity = {
  id: string;
  email: string;
  name?: string;
  emailVerified?: boolean;
  sessionId: string;
};
export type LinkPurpose = "email" | "recovery";
export type EmailLink = { kind: "otp" | "fastapi"; token: string; purpose: LinkPurpose };
export type MailReceipt = { preview?: string; retryAfter?: number };
export type AuthReceipt = MailReceipt & { destination?: string; expiresAt?: number };

export interface AuthRepository {
  signIn(input: { email: string; password: string }): Promise<Result<UserIdentity>>;
  register(input: {
    fullName: string;
    email: string;
    password: string;
  }): Promise<Result<MailReceipt>>;
  sendLink(email: string, purpose: LinkPurpose): Promise<Result<MailReceipt>>;
  consumeLink(link: EmailLink): Promise<Result<{ user: UserIdentity; purpose: LinkPurpose }>>;
  getIdentity(): Promise<UserIdentity | null>;
  updateProfile(fullName: string): Promise<Result<null>>;
  updatePassword(password: string): Promise<Result<null>>;
  signOut(): Promise<void>;
}
