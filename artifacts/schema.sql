-- ============================================================
-- LOOKUP TABLES
-- ============================================================

CREATE TABLE "status"(
    "status" SMALLINT NOT NULL,
    "description" VARCHAR(64) NOT NULL
);
ALTER TABLE "status" ADD PRIMARY KEY("status");

-----------------------------------------------------------

CREATE TABLE "msgtype"(
    "msgtype" SMALLINT NOT NULL,
    "description" VARCHAR(64) NOT NULL
);
ALTER TABLE "msgtype" ADD PRIMARY KEY("msgtype");

-----------------------------------------------------------

-- ============================================================
-- CONTENT INGESTION
-- ============================================================

CREATE TABLE "ingested"(
    "id" INTEGER NOT NULL GENERATED ALWAYS AS IDENTITY,
    "title" VARCHAR(255) NOT NULL,
    "url" VARCHAR(255) NOT NULL,
    "uploadDate" DATE NOT NULL,
    "insertDate" DATE NOT NULL DEFAULT CURRENT_DATE,
    "status" SMALLINT NOT NULL
);
ALTER TABLE "ingested" ADD PRIMARY KEY("id");
ALTER TABLE "ingested" ADD CONSTRAINT "ingested_url_unique" UNIQUE("url");
ALTER TABLE "ingested" ADD CONSTRAINT "ingested_status_foreign"
    FOREIGN KEY("status") REFERENCES "status"("status")
    ON DELETE RESTRICT ON UPDATE CASCADE;

CREATE INDEX "idx_ingested_status" ON "ingested"("status");
CREATE INDEX "idx_ingested_upload_date" ON "ingested"("uploadDate");

-----------------------------------------------------------

-- ============================================================
-- GLOBAL CHANNELS
-- ============================================================

CREATE TABLE "channel"(
    "id" INTEGER NOT NULL GENERATED ALWAYS AS IDENTITY,
    "url" VARCHAR(255) NOT NULL UNIQUE,
    "name" VARCHAR(128) NOT NULL,
    "profileImg" VARCHAR(255),
    "createdAt" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "isActive" BOOLEAN NOT NULL DEFAULT TRUE
);
ALTER TABLE "channel" ADD PRIMARY KEY("id");

CREATE INDEX "idx_channel_name" ON "channel"("name");
CREATE INDEX "idx_channel_active" ON "channel"("isActive");

-----------------------------------------------------------

-- ============================================================
-- CHAT SESSIONS (channel-agnostic)
-- ============================================================

CREATE TABLE "chat"(
    "id" INTEGER NOT NULL GENERATED ALWAYS AS IDENTITY,
    "title" VARCHAR(255),
    "createdAt" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    -- "userId" INTEGER -- Reserved for future multi-user support
);
ALTER TABLE "chat" ADD PRIMARY KEY("id");

CREATE INDEX "idx_chat_created" ON "chat"("createdAt");

-----------------------------------------------------------

-- ============================================================
-- MESSAGES & CHANNEL RESPONSES
-- ============================================================

CREATE TABLE "message"(
    "id" INTEGER NOT NULL GENERATED ALWAYS AS IDENTITY,
    "chatId" INTEGER NOT NULL,
    "parentMessageId" INTEGER,  -- NULL for user prompts, set for channel responses
    "channelId" INTEGER,        -- NULL for user prompts, set for channel responses
    "msgtype" SMALLINT NOT NULL,
    "messageText" TEXT,
    "response_metadata" JSONB,
    "createdAt" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
ALTER TABLE "message" ADD PRIMARY KEY("id");
ALTER TABLE "message" ADD CONSTRAINT "message_chat_foreign"
    FOREIGN KEY("chatId") REFERENCES "chat"("id")
    ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE "message" ADD CONSTRAINT "message_parent_foreign"
    FOREIGN KEY("parentMessageId") REFERENCES "message"("id")
    ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE "message" ADD CONSTRAINT "message_channel_foreign"
    FOREIGN KEY("channelId") REFERENCES "channel"("id")
    ON DELETE SET NULL ON UPDATE CASCADE;
ALTER TABLE "message" ADD CONSTRAINT "message_msgtype_foreign"
    FOREIGN KEY("msgtype") REFERENCES "msgtype"("msgtype")
    ON DELETE RESTRICT ON UPDATE CASCADE;

CREATE INDEX "idx_message_chat_created" ON "message"("chatId", "createdAt");
CREATE INDEX "idx_message_parent" ON "message"("parentMessageId");
CREATE INDEX "idx_message_channel" ON "message"("channelId");

-----------------------------------------------------------

-- ============================================================
-- USER PROMPT → CHANNEL SELECTION
-- ============================================================

CREATE TABLE "message_channel"(
    "messageId" INTEGER NOT NULL,
    "channelId" INTEGER NOT NULL
);
ALTER TABLE "message_channel" ADD PRIMARY KEY("messageId", "channelId");
ALTER TABLE "message_channel" ADD CONSTRAINT "message_channel_message_foreign"
    FOREIGN KEY("messageId") REFERENCES "message"("id")
    ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE "message_channel" ADD CONSTRAINT "message_channel_channel_foreign"
    FOREIGN KEY("channelId") REFERENCES "channel"("id")
    ON DELETE CASCADE ON UPDATE CASCADE;

CREATE INDEX "idx_message_channel_message" ON "message_channel"("messageId");
CREATE INDEX "idx_message_channel_channel" ON "message_channel"("channelId");

-----------------------------------------------------------