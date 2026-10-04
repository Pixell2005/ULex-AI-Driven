import {
  createContext,
  useContext,
  useState,
  useEffect,
  ReactNode,
} from "react";
import { supabase } from "../lib/supabase";
import type { Session } from "@supabase/supabase-js";

export type Role = "student" | "teacher" | "admin";

export interface User {
  id: string;
  name: string;
  email: string;
  role: Role;
  level?: string;
  avatar?: string;
}

interface AppContextValue {
  user: User | null;
  session: Session | null;
  authLoading: boolean;
  login: (user: User) => void;
  logout: () => Promise<void>;
}

const AppContext = createContext<AppContextValue>({
  user: null,
  session: null,
  authLoading: true,
  login: () => {},
  logout: async () => {},
});

export function AppProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  // authLoading starts true until the first onAuthStateChange fires,
  // preventing a flash of "unauthenticated" on page load.
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    // Sync with the real Supabase Auth session on mount and on every
    // sign-in / sign-out / token-refresh event.
    const { data: { subscription } } = supabase.auth.onAuthStateChange(
      (_event, newSession) => {
        setSession(newSession);

        if (!newSession) {
          // Signed out — clear user state
          setUser(null);
          setAuthLoading(false);
          return;
        }

        // If a session exists, defer the profile fetch to avoid a
        // Supabase client deadlock (never call supabase inside
        // onAuthStateChange synchronously).
        setTimeout(async () => {
          const { data: profile } = await supabase
            .from("profiles")
            .select("id, name, email, role, status, cefr_level, avatar_url")
            .eq("id", newSession.user.id)
            .maybeSingle();

          if (profile) {
            setUser({
              id: profile.id,
              name: profile.name,
              email: profile.email,
              role: profile.role as Role,
              level: profile.cefr_level ?? undefined,
              avatar: profile.avatar_url ?? undefined,
            });
          } else {
            // Auth user exists but no profile row — treat as unauthenticated
            setUser(null);
          }
          setAuthLoading(false);
        }, 0);
      }
    );

    return () => {
      subscription.unsubscribe();
    };
  }, []);

  // login() is kept for backward compatibility with pages that call it
  // directly (e.g. after verifying role in Login.tsx). It does NOT
  // create an auth session — the real session is managed by Supabase.
  function login(u: User) {
    setUser(u);
  }

  async function logout() {
    await supabase.auth.signOut();
    // onAuthStateChange fires automatically and clears user/session state.
  }

  return (
    <AppContext.Provider value={{ user, session, authLoading, login, logout }}>
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  return useContext(AppContext);
}
