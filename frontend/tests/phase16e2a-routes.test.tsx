import { afterEach, expect, it, vi } from "vitest";
import { isValidElement } from "react";
import RequireRole from "../src/components/auth/RequireRole";

vi.mock("../src/lib/supabase", () => ({ supabase: { auth: { onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }) } } }));
vi.mock("react-router", async () => {
  const actual = await vi.importActual<typeof import("react-router")>("react-router");
  return { ...actual, createBrowserRouter: (routes: unknown[]) => ({ routes }) };
});
afterEach(() => { vi.unstubAllEnvs(); vi.resetModules(); });

it("production route tree omits the developer AI page", async () => {
  vi.stubEnv("DEV", false);
  const { router } = await import("../src/routes");
  expect(router.routes.some(route => route.path === "/dev/ai-test")).toBe(false);
}, 30000);
it("development developer AI page has an Admin role guard", async () => {
  vi.stubEnv("DEV", true);
  const { router } = await import("../src/routes");
  const route = router.routes.find(route => route.path === "/dev/ai-test");
  expect(route).toBeDefined();
  expect(isValidElement<{ role: string }>(route?.element) && route.element.props.role).toBe("admin");
  // The imported module resets between modes, so compare the guard name rather than identity.
  expect(isValidElement(route?.element) && (route.element.type as typeof RequireRole).name).toBe("RequireRole");
}, 30000);
