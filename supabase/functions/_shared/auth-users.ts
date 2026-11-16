export interface AuthUser {
  id: string;
  email?: string;
  user_metadata?: Record<string, unknown>;
}
export interface AuthAdmin {
  listUsers(options: { page: number; perPage: number }): Promise<{ data: { users: AuthUser[]; nextPage?: number | null; lastPage?: number } | null; error: unknown }>;
}
export function normalizeEmail(email: string): string { return email.trim().toLowerCase(); }
export async function findAuthUser(admin: AuthAdmin, email: string): Promise<AuthUser | null> {
  const target = normalizeEmail(email);
  for (let page = 1; ; page++) {
    const { data, error } = await admin.listUsers({ page, perPage: 100 });
    if (error || !data || !Array.isArray(data.users)) throw new Error("Account lookup failed");
    const match = data.users.find(u => u.email && normalizeEmail(u.email) === target);
    if (match) return match;
    // Request successive pages until a short/empty page. Do not depend on Link
    // parsing (some SDK releases truncate multi-digit page numbers).
    if (data.users.length < 100) return null;
  }
}
