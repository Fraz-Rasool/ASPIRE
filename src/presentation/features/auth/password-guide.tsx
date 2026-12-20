"use client";

import { Check, Circle } from "lucide-react";
import { passwordChecks } from "@/domain/schemas/auth";
import { cn } from "@/lib/utils/cn";

export function PasswordGuide({ password }: { password: string }) {
  const rules = passwordChecks(password);
  const count = rules.filter((rule) => rule.complete).length;
  const length = Array.from(password).length;
  const level = !password ? 0 : count < rules.length ? 1 : length < 13 ? 2 : 3;
  const description = ["Enter a password", "Needs improvement", "Meets requirements", "Stronger"][
    level
  ];
  return (
    <div className="password-guide">
      <div className="strength-caption">
        <span>Password strength</span>
        <strong>{description}</strong>
      </div>
      <div className="strength-track" aria-hidden="true">
        {[1, 2, 3].map((part) => (
          <span
            key={part}
            className={cn(
              part <= level
                ? level === 1
                  ? "bg-warning"
                  : level === 2
                    ? "bg-primary"
                    : "bg-success"
                : "bg-muted-foreground/25",
            )}
          />
        ))}
      </div>
      <ul>
        {rules.map(({ label, complete }) => (
          <li key={label} className={complete ? "text-success" : undefined}>
            {complete ? (
              <Check aria-hidden="true" size={13} />
            ) : (
              <Circle aria-hidden="true" size={10} />
            )}
            <span className="sr-only">{complete ? "Met: " : "Required: "}</span>
            {label}
          </li>
        ))}
      </ul>
    </div>
  );
}
