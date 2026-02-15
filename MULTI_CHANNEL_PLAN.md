## Multi-Channel Chat Feature – Planning & Tracking

This document tracks requirements, design decisions, and implementation tasks for adding multi-channel querying to SmartTubeMate. Update it before making code changes so future updates can reference a single source of truth.

---

### 1. Goals & Requirements

1. **Single chat, multiple channels** – Each user prompt (chat turn) can target any combination of channels.
2. **Parallel responses** – Backend streams answers for every selected channel concurrently via SSE.
3. **Per-channel persistence** – Store the user prompt once and one response per channel with metadata.
4. **History & replay** – Conversation history shows each user query and the corresponding channel answers; users can change channel selection on every turn.
5. **Extensible** – Schema should support future features such as user accounts or additional message types without major rewrites.

---

### 2. Database Snapshot (PostgreSQL)

| Table | Purpose | Key Columns |
| --- | --- | --- |
| `status`, `msgtype` | Lookup tables | unchanged |
| `ingested` | Video ingestion pipeline | unchanged |
| `channel` | Global channel catalog | `id`, `url`, `name`, `profileImg`, `isActive` |
| `chat` | Conversation thread | `id`, `title`, timestamps |
| `message` | User prompts + channel responses | `id`, `chatId`, `parentMessageId`, `channelId`, `msgtype`, `messageText`, `response_metadata` |
| `message_channel` | Selected channels per user prompt | `messageId`, `channelId` |

Notes:
- User prompt = `message` row with `parentMessageId NULL`, `channelId NULL`, `msgtype = 1`.
- Channel response = `message` row with `parentMessageId = <prompt id>`, `channelId = <channel>`, `msgtype = 2`.
- `message_channel` records which channels were requested for each prompt.

---

### 3. Backend Changes (High-Level)

1. **ORM/DB Layer**
   - Update SQLAlchemy models to mirror the new schema (`Chat`, `Message`, `MessageChannel`).
   - Refactor database helpers to insert user messages, channel responses, and message-channel links.
   - Provide query helpers to fetch conversations grouped by prompt → responses.

2. **Chatbot Service**
   - Cache retrievers per channel (`{channel_id: retriever}`).
   - Expose an async generator that streams tokens for a specific channel using cached retrievers.

3. **API Endpoints (`app/app.py`)**
   - Replace `/chat/{channel_id}/{chat_id}/stream` with `/chat/{chat_id}/stream`.
   - Request payload: `{ "query": "...", "channel_ids": [1, 2, ...] }`.
   - Workflow:
     1. Insert user message; store `message_channel` rows.
     2. Launch SSE tasks per channel, pushing events tagged with `channelId`.
     3. Persist each channel’s final answer + metadata when complete.
   - Update helper endpoints (`add_chat`, `load_channel`, `get_conversation`) to the new schema.

4. **Logging & Error Handling**
   - Include `chatId`, `parentMessageId`, and `channelId` in log entries for traceability.
   - Ensure SSE stream surfaces per-channel errors without breaking other channels.

---

### 4. Planned Work Breakdown

| Priority | Task | Status |
| --- | --- | --- |
| P0 | Update ORM models (`chat`, `message`, `message_channel`) | ☑ |
| P0 | Refactor DB operations + chat utils for new schema | ☑ |
| P1 | Review current ingestion work, try to use single collection for all channels instead of different for each channel  | ☑ |
| P2 | Change chatbot to support single collection retriever instead of different retreiver (filtering on channels ids in metadata) | ☑ |
| P3 | Redesign `/chat/{chat_id}/stream` endpoint + SSE payload format | ☑ |
| P4 | Persist per-channel responses + metadata in background tasks | ☑ |
| P5 | Adjust conversation/history endpoints + logging and any other effected area or endpoints| ☑ |
| P6 | Document those APIs which changed for frontend to integrate correctly | ☑ |

Update the status column as tasks progress (☐ pending, ☐ in_progress, ☑ done).

---

### 5. Open Questions / Future Considerations

1. **Frontend contract** – Need a finalized SSE event schema so the UI can render channel comparisons.
2. **User management** – If/when user accounts are introduced, `chat` should reference `userId`.
3. **Rate limiting & cost control** – Parallel channel queries may increase token usage; consider per-channel throttling.
4. **Caching** – Investigate caching retrieved docs per channel to reduce duplicate vector DB reads when the same question hits multiple channels.

---

Keep this document synchronized with actual implementation steps. Before each new change, record the requirement here so future contributors know the context and rationale. 

