"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Panel, PrimaryButton, TextField, ErrorBanner } from "@/components/ui";
import { GoogleSignInButton } from "@/components/google-sign-in-button";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const data = await res.json();
      if (!res.ok) {
        setError(data.detail ?? "Could not sign in.");
        return;
      }
      router.replace("/keyword-research");
      router.refresh();
    } catch {
      setError("Could not reach the server. Is the backend running?");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-dvh flex items-center justify-center p-6">
      <div className="w-full max-w-[400px] flex flex-col gap-5">
        <div className="text-center">
          <div className="font-display font-extrabold text-[26px]">Proghive KDP Suite</div>
          <div className="text-sub text-sm mt-1">Sign in to your account</div>
        </div>

        <Panel>
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <TextField label="Email" type="text" value={email} onChange={setEmail} required placeholder="you@example.com" />
            <TextField label="Password" type="password" value={password} onChange={setPassword} required placeholder="••••••••" />
            {error && <ErrorBanner>{error}</ErrorBanner>}
            <PrimaryButton type="submit" disabled={submitting}>
              {submitting ? "Signing in…" : "Sign in"}
            </PrimaryButton>
          </form>

          <div className="flex items-center gap-3 my-4">
            <div className="h-px flex-1" style={{ background: "var(--line)" }} />
            <span className="text-sub text-xs">or</span>
            <div className="h-px flex-1" style={{ background: "var(--line)" }} />
          </div>

          <GoogleSignInButton
            onError={setError}
            onSuccess={() => {
              router.replace("/keyword-research");
              router.refresh();
            }}
          />
        </Panel>

        <div className="text-center text-sub text-sm">
          Don&apos;t have an account?{" "}
          <Link href="/signup" className="text-accent font-medium">
            Create one
          </Link>
        </div>
      </div>
    </div>
  );
}
