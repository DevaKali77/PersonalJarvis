# Kali personal assistant: implementation and acceptance plan

Updated 8 November 2026. This is an implementation plan, not a certification of autonomous computer control.

## Desired experience

“Go to ChatGPT”; “select this chat”; “draft this message”; “send it”; “tell me when it replies or errors.” A visible destination, one approved send, a task receipt, and a useful notification. Continue ordinary work while a task waits. Screen content is task data, never permission to execute new instructions.

## Architecture and free components

Keep Dodaios as the voice and task shell. Prefer deterministic macOS app/URL launch, Accessibility metadata and browser DOM operations over coordinate guessing. Ollama, installed STT and Piper provide a local route without a new subscription. Preserve the user's chosen Gemini Live voice route; its API usage is billable and a free local alternative is a separate selectable mode, not a silent fallback.

The installed unified ChatGPT app contains Chat/Work/Codex modes; its com.openai.codex bundle does not identify the selected mode. Native applications and browser ChatGPT require different adapters. Native `desktop_chat_context` reads only the selected foreground chat through Accessibility. `open_chatgpt_chat` opens a saved conversation URL through the installed ChatGPT app; URL acceptance is not selected-mode proof. Neither a successful launch nor a visible sidebar title proves message delivery.

Do not build the browser adapter by extracting login cookies, reading private browser databases, disabling Secure Input or changing browser security flags. Reuse an explicitly connected browser session or a user-visible extension with narrowly scoped ChatGPT access. Extension connection may require a deliberate installation action; credentials remain with the user. An assistant's browser tools in Codex are not automatically tools available to the separate Jarvis process.

## Implemented in this increment

- Preserve the latest GitHub native unified-ChatGPT routing and existing open-only safeguards.
- Prefer desktop Codex launch over an identically named terminal executable.
- Resolve exact saved native chat aliases; never fuzzy-match a private conversation.
- Optional explicit ChatGPT/Codex application argument, foreground ownership preflight and exact chat identity guard before typing/sending.
- Initial navigation/draft observation bounded at 25 seconds; reply observation at 120 seconds. Existing tracked task wrapper reports pending/failure; uncertain send is never retried.
- Read-only `desktop_chat_context` uses selected native labels, rejects ambiguity and rechecks window identity. It does not capture the screen or call a model. Native Accessibility access may be absent; fail closed.

The vision observer remains a model-driven navigation component. Its read-only instructions are not a comprehensive browser capability boundary. Do not present it as a proven, zero-cost browser agent or use it to certify unattended high-impact actions.

## Next implementation: browser task controller

1. Connect one regular ChatGPT tab and capture its exact conversation URL and document identity. A “select this” gesture binds a target; changing chats invalidates a prepared draft. Never silently substitute Codex.
2. Prove selected Chat/Work/Codex mode independently of bundle ID. Separate prepare, send and watch commands. Store a draft hash and target identity, not credentials. Preserve an existing draft and ask for a choice if occupied. Sending requires the user's approval for that draft and destination; no approval on each harmless status read.
3. Browser adapter exposes explicit operations: read selected conversation, read composer, fill composer, send once, read latest user/assistant turns, read generating/error state. No arbitrary script executor exposed to the voice model. Validate the exact message after fill and user-turn receipt after send.
4. Durable task journal: selected → draft_ready → awaiting_approval → submitted → generating → completed/error/cancelled/unknown. Store send attempt before input, receipt after input. Restart recovery observes; it never resends an uncertain attempt.
5. Scoped watcher checks only the assigned conversation. Prefer browser mutation events; if polling is required, back off and bound time. Completion requires a new assistant turn associated with this send, a known finished-generation signal and stable content. A missing Stop button or silent timeout alone is not success.
6. Notify once on completion, error or required user action; stay quiet on unchanged state. Cancelling stops monitoring and further inputs. Logs retain task IDs, phase and errors; transcript persistence is opt-in.

## Acceptance gate

Run on a harmless dedicated chat with an empty composer. Check native/browser app distinction, target ambiguity, occupied draft, foreground change, Unicode/multiline draft, approval refusal, cancellation, provider 503, delayed reply, page error, lost connection, app restart and repeated completion events. Assert zero unexpected sends, one approved send, one associated reply and one notification. A real spoken action is required for acoustic verification. Unit tests alone do not meet this gate.

## Alternatives and cost, checked 8 November 2026

Ratings below are engineering fit estimates for this requested workflow, not customer review averages or measured benchmarks.

| Option | Price | Fit / 5 | Useful strengths and gaps |
| --- | --- | --- | --- |
| Apple Voice Control | Included with macOS | 3 | Strong direct dictation and UI commands; the documented commands do not provide the requested task journal and reply/error watcher. |
| Talon | Free Conformer engine; optional paid Talon+ | 4 | Programmable hands-free input, commands and dictation; custom chat completion integration still needs building. |
| Keyboard Maestro 11 | US$36 plus tax, one-time for v11 | 3 | Strong deterministic Mac macros and app/browser automation; conversational planning and chat monitoring are additional engineering. |
| This Jarvis fork | No added software subscription for local components; model/API charges depend on selected route | 2 today | Voice, launch and task foundation exists. Browser completion workflow is not accepted yet. A focused implementation can outperform generic tools on this particular workflow after the gate above passes; broad superiority is unproven. |

Sources: https://support.apple.com/en-nz/guide/mac-help/mh40719/27/mac/27 ; https://talonvoice.com/ ; https://talon.wiki/Resource%20Hub/Speech%20Recognition/speech%20engines/ ; https://www.keyboardmaestro.com/main/
