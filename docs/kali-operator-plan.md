# Kali voice operator

Kali coordinates the user's assigned work. Codex is the primary coding agent;
Gemini is a reviewer. The same permissions and explicit action approvals apply
whether an action originates in voice, a terminal or a chat.

## Implemented in this increment

- Native voice now forwards an explicit Thinking pause to the provider.
- `mute_microphone` handles a direct spoken mute request through the normal tool
  gateway. It never unmutes. The latest caption authorizes the command; older
  conversation context cannot authorize it. Mute does not wait for screen work
  and its old receipt cannot be replayed as a fresh mute confirmation.
- `chrome_tabs` resolves existing Chrome windows and tabs using native metadata.
  A unique target can be brought forward. Ties and duplicate titles return
  candidates without guessing. It neither edits pages nor submits messages.
- Voice instructions favor action receipts, concise replies and waiting for the
  user's next instruction instead of inventing personal details or questions.

Native selection and visible success are separate facts. A successful Chrome
activation receipt still needs a fresh foreground check before claiming that
the requested content is visible. On macOS, Chrome Automation consent can be
required in addition to Accessibility and Screen Recording.

## Agent workflow

Use the existing `workspace-orchestrate` implementation, stable workspace and
terminal IDs, task receipts and bounded watches. Do not create a second scheduler
or continuously record the desktop. A workspace can contain Codex plus a custom
Gemini CLI registered as `gemini --approval-mode plan`.

1. Resolve the user's project, agent and destination. Show the selected workspace
   when the user asks to see it. Opening a workspace is not task completion.
2. Submit the assigned task once and retain its receipt and destination.
3. Watch the assigned task. Notify on completion, failure or a required decision;
   remain quiet while nothing actionable changes.
4. Inspect the result and relevant checks before declaring success. Approval or
   login prompts remain for the user. Gemini's custom CLI completion parser is
   not certified; unknown status remains unknown.

Existing desktop ChatGPT conversations require a separate verified binding to
mode and conversation. A bundle ID, selected title or generic idle screen is not
enough. Draft, send and watch remain distinct operations, and uncertain sends
must be inspected before retrying.

## Herdr adapter

The user means Herdr. Its native desktop app and its older TUI have different
control surfaces: the desktop app uses `herdr-app` and core `hc`; do not assume
the TUI's `herdr agent` commands control the desktop app.

The desktop integration should read the installed version's
`~/.config/herdr-app/AGENTS.md` and `hc --skill`, then bind assigned tasks to
stable terminal IDs and agent reports. Start with read-only discovery and
status. Add sending only after target, draft preservation, exactly-once delivery
and completion receipts are verified. Never infer successful task completion
from an idle status alone or approve another agent's permission prompt.

No Herdr connector is certified in this increment. Do not advertise one merely
because the native app can be opened. Do not use arbitrary shell execution as
a substitute for a bounded integration.

References: [Herdr app guide](https://herdr.dev/guide/),
[Herdr agent automation](https://herdr.dev/tui/docs/agent-automation/).
