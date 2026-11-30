import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { Building2, Lock, Mail } from "lucide-react";
import { Logo, Btn } from "@/components/ui-kit";
import { campuses } from "@/lib/library-data";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Sign in — Aalto Commons University Library" },
      { name: "description", content: "Sign in to the distributed university library system serving all campuses." },
      { property: "og:title", content: "Sign in — Aalto Commons University Library" },
      { property: "og:description", content: "One library network across every university campus." },
    ],
  }),
  component: Login,
});

function Login() {
  const nav = useNavigate();
  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <div className="w-full max-w-md">
        <div className="mb-8 flex justify-center"><Logo /></div>
        <div className="rounded-xl border bg-card p-8 shadow-sm">
          <h1 className="font-display text-2xl font-semibold">Sign in</h1>
          <p className="mt-1 text-sm text-muted-foreground">Use your university account to access the library.</p>
          <form className="mt-6 space-y-4" onSubmit={(e) => { e.preventDefault(); nav({ to: "/student" }); }}>
            <label className="block">
              <span className="text-sm font-medium">University email</span>
              <div className="relative mt-1.5">
                <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input type="email" defaultValue="emma.virtanen@uni.fi" className="w-full rounded-md border bg-card py-2.5 pl-9 pr-3 text-sm outline-none focus:border-ring focus:ring-2 focus:ring-ring/20" />
              </div>
            </label>
            <label className="block">
              <div className="flex justify-between">
                <span className="text-sm font-medium">Password</span>
                <a href="#" className="text-sm text-primary hover:underline">Forgot password?</a>
              </div>
              <div className="relative mt-1.5">
                <Lock className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input type="password" defaultValue="password123" className="w-full rounded-md border bg-card py-2.5 pl-9 pr-3 text-sm outline-none focus:border-ring focus:ring-2 focus:ring-ring/20" />
              </div>
            </label>
            <Btn type="submit" className="w-full py-2.5">Sign in</Btn>
          </form>
        </div>
        <div className="mt-6 flex items-center justify-center gap-2 text-xs text-muted-foreground">
          <Building2 className="h-3.5 w-3.5" />
          One account across {campuses.length} campuses: {campuses.map((c) => c.name.replace(" Campus", "")).join(" · ")}
        </div>
      </div>
    </div>
  );
}
