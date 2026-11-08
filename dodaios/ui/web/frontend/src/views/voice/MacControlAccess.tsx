import { useEffect, useState } from "react";
import { isEmbeddedMacWindow } from "@/lib/embeddedDesktop";

type Permission = { id: string; label: string; status: string; can_request: boolean; can_open_settings: boolean; detail?: string };
const CORE = new Set(["microphone", "screen_recording", "accessibility", "input_monitoring"]);

/** User-operated recovery only: mounting reads status and never requests a grant. */
export function MacControlAccess() {
  const [rows, setRows] = useState<Permission[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const enabled = isEmbeddedMacWindow();
  async function refresh() {
    try {
      const response = await fetch("/api/permissions/status");
      if (!response.ok) throw new Error(`Could not check access (${response.status}).`);
      const snapshot = await response.json();
      setRows((snapshot.permissions || []).filter((row: Permission) => CORE.has(row.id)));
      setError("");
    } catch (cause) { setError(String(cause)); }
  }
  useEffect(() => {
    if (!enabled) return;
    void refresh();
    const focus = () => { void refresh(); };
    window.addEventListener("focus", focus);
    return () => window.removeEventListener("focus", focus);
  }, [enabled]);
  if (!enabled) return null;
  async function recover(row: Permission) {
    setBusy(true); setError(""); setNotice("");
    try {
      const operation = row.can_request ? "request" : "open-settings";
      const response = await fetch(`/api/permissions/${encodeURIComponent(row.id)}/${operation}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        ...(row.can_request ? { body: JSON.stringify({ feature: row.id === "microphone" ? "voice" : "computer_use" }) } : {}),
      });
      const result = await response.json();
      if (!response.ok || result.ok === false) throw new Error(result.message || result.detail || `Request failed (${response.status}).`);
      setNotice("Complete the macOS prompt or settings change, then click Check again. macOS chooses whether Touch ID or your password is required.");
      await refresh();
    } catch (cause) { setError(String(cause)); }
    finally { setBusy(false); }
  }
  return <section aria-label="Mac control access" className="mx-4 my-2 rounded-lg border border-border p-3 text-sm">
    <div className="flex items-center justify-between gap-3"><h2 className="font-medium">Mac control access</h2>
      <button type="button" disabled={busy} onClick={() => void refresh()} className="rounded border px-2 py-1">Check again</button></div>
    <p className="mt-1 text-muted-foreground">These grants let the app hear you, see the screen and operate controls. Sending or deleting still follows your action approvals.</p>
    <ul className="mt-2 space-y-1">{rows.map(row => <li key={row.id} className="flex items-center justify-between gap-3">
      <span>{row.label}: {row.status === "granted" ? "Allowed" : row.status.replaceAll("_", " ")}</span>
      {row.status !== "granted" && (row.can_request || row.can_open_settings) && <button type="button" disabled={busy} onClick={() => void recover(row)} className="rounded border px-2 py-1">{row.can_request ? "Ask macOS" : "Open System Settings"}</button>}
    </li>)}</ul>
    {notice && <p role="status" className="mt-2">{notice}</p>}
    {error && <p role="alert" className="mt-2 text-destructive">{error}</p>}
  </section>;
}
