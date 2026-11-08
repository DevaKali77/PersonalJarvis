import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MacControlAccess } from "./MacControlAccess";
vi.mock("@/lib/embeddedDesktop", () => ({ isEmbeddedMacWindow: () => true }));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const row = { id: "accessibility", label: "Accessibility", status: "denied", can_request: false, can_open_settings: true };
it("reads access on mount and only opens settings after a click", async () => {
  const request = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ permissions: [row] }) });
  vi.stubGlobal("fetch", request);
  render(<MacControlAccess />);
  await screen.findByText("Accessibility: denied");
  expect(request.mock.calls.every(call => !call[1])).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "Open System Settings" }));
  await waitFor(() => expect(request).toHaveBeenCalledWith("/api/permissions/accessibility/open-settings", expect.objectContaining({ method: "POST" })));
});
it("shows request errors instead of silently failing", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce({ ok: true, json: async () => ({ permissions: [row] }) })
    .mockResolvedValueOnce({ ok: false, status: 403, json: async () => ({ detail: "Request refused" }) }));
  render(<MacControlAccess />);
  fireEvent.click(await screen.findByRole("button", { name: "Open System Settings" }));
  expect((await screen.findByRole("alert")).textContent).toContain("Request refused");
});
