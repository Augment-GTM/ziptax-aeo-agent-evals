"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/cn";

export function NavLink({
  href,
  match,
  children,
  variant = "pill",
}: {
  href: string;
  match?: string[];
  children: React.ReactNode;
  variant?: "pill" | "tab";
}) {
  const pathname = usePathname();
  const active = (match ?? [href]).some((m) => pathname === m || pathname.startsWith(`${m}/`));

  if (variant === "tab") {
    return (
      <Link
        href={href}
        className={cn(
          "-mb-px border-b-2 px-1 pb-3 text-sm font-medium",
          active ? "border-brand-600 text-zinc-900" : "border-transparent text-zinc-500 hover:text-zinc-800",
        )}
      >
        {children}
      </Link>
    );
  }

  return (
    <Link
      href={href}
      className={cn(
        "rounded-md px-3 py-1.5 font-medium",
        active ? "bg-zinc-100 text-zinc-900" : "text-zinc-600 hover:text-zinc-900",
      )}
    >
      {children}
    </Link>
  );
}
