# SmartTubeMate – Multi-Channel Chatbot

## Updated API Contracts (Multi-Channel Release)

### 1. Chat Creation & Listing

#### `POST /channels/{channel_id}/add_chat`
- **Purpose:** Create a new chat thread (channel ID is recorded for history but no longer binds all future messages).
- **Body:** _none_
- **Response:** `{ "status": "success", "chat_id": 123 }`

#### `GET /chats?limit=50`
- **Purpose:** Fetch recent chats regardless of channel.
- **Query params:** `limit` (optional, default `50`)
- **Response:** `{ "status": "success", "Chats": [ { "id": 123, "title": "..." } ] }`

> Legacy `GET /channels/{channel_id}/chats` still exists but ignores `channel_id` and emits a warning; migrate to `/chats`.

### 2. Chat Streaming (Multi-Channel)

#### `POST /chat/{chat_id}/stream`
- **Body:**
  ```json
  {
    "query": "How is channel X doing?",
    "channel_ids": [12, 34, 56]
  }
  ```
- **Behavior:**
  - Stores the user prompt once (`msgtype=1`) and records selected `channel_ids`.
  - Launches one SSE worker per channel; each worker emits:
    - `event: metadata` → `{ "channelId": 12, "metadata": [...] }`
    - Default `data` events for tokens → `{ "channelId": 12, "token": "H" }`
    - `event: complete` or `event: error` when finished.
  - After streaming, each channel’s full answer + metadata is persisted as a child message tied to the parent prompt.

- **SSE payload example:**
  ```
  event: metadata
  data: {"channelId":12,"metadata":[...]}

  data: {"channelId":12,"token":"H"}
  data: {"channelId":12,"token":"i"}

  event: complete
  data: {"channelId":12,"answer":"Hi ...","metadata":[...]}
  ```

### 3. Conversation History

#### `GET /chat/{chat_id}`
- **Purpose:** Retrieve a chat’s grouped conversation history.
- **Response shape:**
  ```json
  [
    {
      "id": 201,
      "msgType": 1,
      "msgText": "What's new today?",
      "createdAt": "...",
      "responses": [
        { "id": 202, "channelId": 12, "msgText": "...", "metadata": {...} },
        { "id": 203, "channelId": 34, "msgText": "...", "metadata": {...} }
      ]
    }
  ]
  ```
- Each parent entry corresponds to a user prompt, and `responses` contains one entry per channel answer.

### 4. Supporting Notes
- **Message schema:** User prompts set `channel_id = NULL`, responses record the channel that produced them.
- **Streaming contract:** Frontend must differentiate SSE events via `channelId` and `event` names (`metadata`, `token`, `complete`, `error`).
- **Legacy endpoints:** `/channels/{channel_id}/chats` still returns data but is marked deprecated; frontend should migrate to the new contract to avoid relying on channel-scoped chats.

Update your frontend integration to use the new `/chat/{chat_id}/stream` body, handle tagged SSE events, and consume the grouped history response for accurate per-channel comparisons.