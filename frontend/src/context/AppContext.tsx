import {
  createContext,
  useContext,
  useState,
  useEffect,
  ReactNode,
} from "react";
import { supabase } from "../lib/supabase";
import { clearEvaluationDrafts } from "../lib/evaluation-status";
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
  logout: () => Promise<void>;
}

const AppContext = createContext<AppContextValue>({
  user: null,
  session: null,
  authLoading: true,
  logout: async () => {},
});

export function AppProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  // authLoading starts true until the first onAuthStateChange fires,
  // preventing a flash of "unauthenticated" on page load.
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    let disposed = false;
    let revision = 0;
    let currentUserId: string | null = null;
    // Sync with the real Supabase Auth session on mount and on every
    // sign-in / sign-out / token-refresh event.
    const { data: { subscription } } = supabase.auth.onAuthStateChange(
      (_event, newSession) => {
        const requestRevision = ++revision;
        const nextUserId = newSession?.user.id ?? null;
        if (!nextUserId || (currentUserId && nextUserId !== currentUserId)) clearEvaluationDrafts();
        // Refreshing the same user's token must not unmount an active exercise.
        if (nextUserId !== currentUserId) {
          setUser(null);
          setAuthLoading(!!newSession);
        }
        currentUserId = nextUserId;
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
          if (disposed || requestRevision !== revision) return;
          try {
            const { data: profile, error } = await supabase
              .from("profiles")
              .select("id, name, email, role, status, cefr_level, avatar_url")
              .eq("id", newSession.user.id)
              .maybeSingle();

            if (disposed || requestRevision !== revision) return;
            if (!error && profile && profile.id === newSession.user.id &&
                profile.status === "Active" &&
                ["student", "teacher", "admin"].includes(profile.role)) {
              setUser({
                id: profile.id,
                name: profile.name,
                email: profile.email,
                role: profile.role as Role,
                level: profile.cefr_level ?? undefined,
                avatar: profile.avatar_url ?? undefined,
              });
            } else {
              // Missing, inactive, invalid, or unreadable profiles fail closed.
              setUser(null);
            }
          } catch {
            if (disposed || requestRevision !== revision) return;
            setUser(null);
          }
          setAuthLoading(false);
        }, 0);
      }
    );

    return () => {
      disposed = true;
      ++revision;
      subscription.unsubscribe();
    };
  }, []);

  async function logout() {
    await supabase.auth.signOut();
    // onAuthStateChange fires automatically and clears user/session state.
  }

  return (
    <AppContext.Provider value={{ user, session, authLoading, logout }}>
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  return useContext(AppContext);
}
