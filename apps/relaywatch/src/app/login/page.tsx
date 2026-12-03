import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { Logo } from "@/components/logo";
import { getCurrentSession } from "@/lib/auth";
import { siteConfig } from "@/lib/config";
import { LoginForm } from "./login-form";

export const metadata: Metadata = { title: "Sign in" };

export default async function LoginPage() {
  if (await getCurrentSession()) redirect("/dashboard");

  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-6 py-12">
      <Logo />
      <div className="mt-8 w-full max-w-sm rounded-xl border border-zinc-200 bg-white p-8 shadow-sm">
        <h1 className="text-lg font-semibold text-zinc-900">Sign in to your workspace</h1>
        <p className="mt-1 text-sm text-zinc-500">Use the email your team invited you with.</p>
        <div className="mt-6">
          <LoginForm />
        </div>
      </div>
      <p className="mt-6 text-sm text-zinc-500">
        Trouble signing in?{" "}
        <a href={`mailto:${siteConfig.supportEmail}`} className="font-medium text-brand-600 hover:text-brand-700">
          Contact support
        </a>
      </p>
    </div>
  );
}
