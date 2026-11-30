import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useEffect, useState, type FormEvent } from "react";
import { Building2, Lock, Mail } from "lucide-react";

import { Logo, Btn } from "@/components/ui-kit";
import { ApiError } from "@/lib/api/client";
import { getRoleHomePath, useAuth } from "@/lib/auth/auth-context";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Sign in — Aalto Commons University Library" },
      {
        name: "description",
        content: "Sign in to the distributed university library system serving all campuses.",
      },
      { property: "og:title", content: "Sign in — Aalto Commons University Library" },
      {
        property: "og:description",
        content: "One library network across every university campus.",
      },
    ],
  }),
  component: Login,
});

function Login() {
  const navigate = useNavigate();
  const { signIn, status, user } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (status === "authenticated" && user) {
      void navigate({ to: getRoleHomePath(user.role) });
    }
  }, [status, user, navigate]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!email.trim() || !password) {
      setError("Enter your university email and password.");
      return;
    }

    setIsSubmitting(true);

    try {
      const authenticatedUser = await signIn(email.trim(), password);
      await navigate({ to: getRoleHomePath(authenticatedUser.role) });
    } catch (requestError) {
      if (requestError instanceof ApiError) {
        if (requestError.status === 401) {
          setError("Invalid email or password. Please try again.");
        } else {
          setError(requestError.message);
        }
      } else {
        setError("Unable to connect to the library service. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  if (status === "loading" || status === "authenticated") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <p className="text-sm text-muted-foreground">Checking your session…</p>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <div className="w-full max-w-md">
        <div className="mb-8 flex justify-center">
          <Logo />
        </div>

        <div className="rounded-xl border bg-card p-8 shadow-sm">
          <h1 className="font-display text-2xl font-semibold">Sign in</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Use your university account to access the library.
          </p>

          <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
            <label className="block">
              <span className="text-sm font-medium">University email</span>
              <div className="relative mt-1.5">
                <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  type="email"
                  autoComplete="username"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  className="w-full rounded-md border bg-card py-2.5 pl-9 pr-3 text-sm outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
                  placeholder="name@university.fi"
                />
              </div>
            </label>

            <label className="block">
              <span className="text-sm font-medium">Password</span>
              <div className="relative mt-1.5">
                <Lock className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  className="w-full rounded-md border bg-card py-2.5 pl-9 pr-3 text-sm outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
                  placeholder="Enter your password"
                />
              </div>
            </label>

            {error && (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/5 px-3 py-2.5 text-sm text-destructive"
              >
                {error}
              </div>
            )}

            <Btn
              type="submit"
              disabled={isSubmitting}
              className="w-full py-2.5"
            >
              {isSubmitting ? "Signing in…" : "Sign in"}
            </Btn>
          </form>
        </div>

        <div className="mt-6 flex items-center justify-center gap-2 text-xs text-muted-foreground">
          <Building2 className="h-3.5 w-3.5" />
          One account across three campuses: A · B · C
        </div>
      </div>
    </div>
  );
}
