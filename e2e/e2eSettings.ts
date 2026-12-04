// The browser tests' own server: one port, never the development server's
// (Astro's dev server uses 4321), so a run never collides with a server Peter
// has open. The one home of the port; playwright.config.ts imports it.

export const E2E_PORT = 4391;
export const E2E_ORIGIN = `http://127.0.0.1:${String(E2E_PORT)}`;
