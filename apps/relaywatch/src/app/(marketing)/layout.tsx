import Link from "next/link";
import { Logo } from "@/components/logo";
import { ButtonLink } from "@/components/ui";
import { getCurrentSession } from "@/lib/auth";
import { siteConfig } from "@/lib/config";

export default async function MarketingLayout({ children }: { children: React.ReactNode }) {
  const session = await getCurrentSession();
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <header className="border-b border-zinc-100">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <div className="flex items-center gap-8">
            <Logo />
            <nav className="hidden gap-6 text-sm text-zinc-600 sm:flex">
              <Link href="/#features" className="hover:text-zinc-900">
                Features
              </Link>
              <Link href="/pricing" className="hover:text-zinc-900">
                Pricing
              </Link>
            </nav>
          </div>
          <div className="flex items-center gap-2">
            {session ? (
              <ButtonLink href="/dashboard">Open dashboard</ButtonLink>
            ) : (
              <>
                <ButtonLink href="/login" variant="ghost">
                  Sign in
                </ButtonLink>
                <ButtonLink href="/pricing">Get started</ButtonLink>
              </>
            )}
          </div>
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-zinc-100 py-10 text-sm text-zinc-500">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6">
          <p>© {new Date().getFullYear()} Relaywatch, Inc.</p>
          <div className="flex gap-6">
            <Link href="/pricing" className="hover:text-zinc-900">
              Pricing
            </Link>
            <a href={`mailto:${siteConfig.supportEmail}`} className="hover:text-zinc-900">
              Support
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
