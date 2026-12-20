"use client";

import * as Dropdown from "@radix-ui/react-dropdown-menu";
import { Check, Monitor, Moon, Sun } from "lucide-react";
import { useTheme } from "@/application/providers/theme";
import { Button } from "./button";

const options = [
  { value: "light", label: "Light", Icon: Sun },
  { value: "dark", label: "Dark", Icon: Moon },
  { value: "system", label: "System", Icon: Monitor },
];

export function ThemeSwitcher() {
  const { theme, setTheme } = useTheme();
  return (
    <Dropdown.Root>
      <Dropdown.Trigger asChild>
        <Button
          variant="outline"
          size="icon"
          className="rounded-full"
          aria-label="Change color theme"
        >
          <Sun aria-hidden="true" className="size-[17px] dark:hidden" />
          <Moon aria-hidden="true" className="hidden size-[17px] dark:block" />
        </Button>
      </Dropdown.Trigger>
      <Dropdown.Portal>
        <Dropdown.Content
          align="end"
          sideOffset={8}
          className="z-50 grid min-w-36 gap-0.5 rounded-lg border border-border bg-card p-1.5 text-sm text-foreground shadow-menu"
        >
          <Dropdown.RadioGroup value={theme} onValueChange={setTheme}>
            {options.map(({ value, label, Icon }) => (
              <Dropdown.RadioItem
                key={value}
                value={value}
                className="flex cursor-default select-none items-center gap-2 rounded-md px-2.5 py-2 outline-none data-[highlighted]:bg-muted"
              >
                <Icon aria-hidden="true" className="size-4" /> {label}
                <Dropdown.ItemIndicator className="ml-auto">
                  <Check aria-hidden="true" className="size-4 text-primary" />
                </Dropdown.ItemIndicator>
              </Dropdown.RadioItem>
            ))}
          </Dropdown.RadioGroup>
        </Dropdown.Content>
      </Dropdown.Portal>
    </Dropdown.Root>
  );
}
