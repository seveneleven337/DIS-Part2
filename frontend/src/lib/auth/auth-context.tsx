import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import {
  getCurrentUser,
  login as loginRequest,
  logout as logoutRequest,
  type User,
  type UserRole,
} from "@/lib/api/auth";
import { hasAccessToken } from "@/lib/auth/session";

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";

interface AuthContextValue {
  user: User | null;
  status: AuthStatus;
  signIn: (email: string, password: string) => Promise<User>;
  signOut: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function getRoleHomePath(role: UserRole): string {
  switch (role) {
    case "student":
      return "/student";
    case "librarian":
      return "/librarian";
    case "admin":
      return "/admin";
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");

  useEffect(() => {
    let active = true;

    async function restoreSession() {
      if (!hasAccessToken()) {
        if (active) {
          setUser(null);
          setStatus("unauthenticated");
        }
        return;
      }

      try {
        const currentUser = await getCurrentUser();

        if (active) {
          setUser(currentUser);
          setStatus("authenticated");
        }
      } catch {
        logoutRequest();

        if (active) {
          setUser(null);
          setStatus("unauthenticated");
        }
      }
    }

    void restoreSession();

    return () => {
      active = false;
    };
  }, []);

  const signIn = useCallback(
    async (email: string, password: string): Promise<User> => {
      const authenticatedUser = await loginRequest(email, password);
      setUser(authenticatedUser);
      setStatus("authenticated");
      return authenticatedUser;
    },
    [],
  );

  const signOut = useCallback(() => {
    logoutRequest();
    setUser(null);
    setStatus("unauthenticated");
  }, []);

  return (
    <AuthContext.Provider value={{ user, status, signIn, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }

  return context;
}
