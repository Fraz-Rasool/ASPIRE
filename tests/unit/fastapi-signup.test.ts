import { expect, test, vi } from "vitest";
import { success } from "@/domain/contracts/auth";

const { cookieJar, request } = vi.hoisted(() => ({
  cookieJar: { get: vi.fn(), set: vi.fn(), delete: vi.fn() },
  request: vi.fn(),
}));

vi.mock("server-only", () => ({}));
vi.mock("next/headers", () => ({ cookies: () => cookieJar }));
vi.mock("@/lib/config/env", () => ({ getConfig: () => ({ secure: true }) }));
vi.mock("@/infrastructure/api/fastapi-client", () => ({ fastapiRequest: request }));

import { fastapiAuth } from "@/infrastructure/repositories/fastapi-auth";

test("keeps the Gmail signup binding in a server-only browser cookie", async () => {
  const binding = "a".repeat(64);
  const email = "analyst@gmail.com";
  request.mockImplementationOnce((_path, schema) =>
    success(schema.parse({ binding, maxAge: 86400 })),
  );
  const receipt = await fastapiAuth.register(
    { email, fullName: "Analyst", password: "Example-42" },
    "",
  );
  expect(receipt).toEqual(success({}));
  expect(cookieJar.set).toHaveBeenCalledWith("aspire_fast_signup", binding, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 86400,
  });

  cookieJar.get.mockReturnValue({ value: binding });
  request.mockResolvedValueOnce(success({}));
  await fastapiAuth.requestLink("resend", { email }, "");
  expect(request).toHaveBeenLastCalledWith("resend", expect.anything(), {
    body: { email, binding },
    client: "",
  });

  const token = "b".repeat(43);
  request.mockResolvedValueOnce(success({ purpose: "email" }));
  await fastapiAuth.confirm({ token, purpose: "email" });
  expect(request).toHaveBeenLastCalledWith("confirm-link", expect.anything(), {
    body: { token, purpose: "email", binding },
  });
  expect(cookieJar.delete).toHaveBeenCalledWith("aspire_fast_signup");
});
