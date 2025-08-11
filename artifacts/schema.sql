CREATE TABLE "status"(
    "status" SMALLINT NOT NULL,
    "description" VARCHAR(64) NOT NULL
);
ALTER TABLE
    "status" ADD PRIMARY KEY("status");

-----------------------------------------------------------

CREATE TABLE "ingested"(
    "id" INTEGER NOT NULL GENERATED ALWAYS AS IDENTITY,
    "title" VARCHAR(255) NOT NULL,
    "url" VARCHAR(255) NOT NULL,
    "uploadDate" DATE NOT NULL,
    "insertDate" DATE NOT NULL,
    "status" SMALLINT NOT NULL
);
ALTER TABLE
    "ingested" ADD PRIMARY KEY("id");
ALTER TABLE
    "ingested" ADD CONSTRAINT "ingested_url_unique" UNIQUE("url");
ALTER TABLE
    "ingested" ADD CONSTRAINT "ingested_status_foreign" FOREIGN KEY("status") REFERENCES "status"("status")
    MATCH SIMPLE ON DELETE CASCADE ON UPDATE CASCADE;

-----------------------------------------------------------

CREATE TABLE "channel"(
    "id" INTEGER NOT NULL GENERATED ALWAYS AS IDENTITY,
    "url" VARCHAR(255) UNIQUE,
    "name" VARCHAR(128) UNIQUE,
    "profileImg" VARCHAR(255) UNIQUE
);
ALTER TABLE 
    "channel" ADD PRIMARY KEY("id");

-----------------------------------------------------------

CREATE TABLE "chat"(
    "channelId" INTEGER,
    "id"    INTEGER,
    "previewText" VARCHAR(64)
);
ALTER TABLE
    "chat" ADD PRIMARY KEY("channelId", "id"); 
ALTER TABLE
    "chat" ADD CONSTRAINT "chat_channel_foreign" FOREIGN KEY("channelId") REFERENCES "channel"("id")
    MATCH SIMPLE ON DELETE CASCADE ON UPDATE CASCADE;

-----------------------------------------------------------

CREATE TABLE "msgtype"(
    "msgtype" SMALLINT NOT NULL,
    "description" VARCHAR(64) NOT NULL
);
ALTER TABLE
    "msgtype" ADD PRIMARY KEY("msgtype");

-----------------------------------------------------------

CREATE TABLE "conversation"(
    "channelId" INTEGER,
    "chatId" INTEGER,
    "id" INTEGER,
    "msgtype" SMALLINT,
    "messageText" TEXT,
    "response_metadata" JSONB
);
ALTER TABLE 
    "conversation" ADD PRIMARY KEY("channelId", "chatId", "id");
ALTER TABLE 
    "conversation" ADD CONSTRAINT "conversation_chat_foreign" FOREIGN KEY("channelId", "chatId")
        REFERENCES "chat"("channelId", "id")
        MATCH SIMPLE ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE 
    "conversation" ADD CONSTRAINT "conversation_msgtype" FOREIGN KEY("msgtype") REFERENCES "msgtype"("msgtype")
    MATCH SIMPLE ON DELETE CASCADE ON UPDATE CASCADE;



-- TRIGGER ON CONVERSATION
CREATE OR REPLACE FUNCTION generate_message_serial()
RETURNS TRIGGER AS $$
BEGIN
    -- get max serial
    NEW.id := COALESCE(
        (SELECT MAX(id) + 1 FROM conversation WHERE "channelId" = NEW."channelId" AND "chatId" = NEW."chatId"),
        1
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_message_serial
BEFORE INSERT ON conversation
FOR EACH ROW
EXECUTE FUNCTION generate_message_serial();

-----------------------------------------------------------

CREATE OR REPLACE FUNCTION generate_chat_id()
RETURNS TRIGGER AS $$
BEGIN
    -- get max serial
    NEW.id := COALESCE(
        (SELECT MAX(id) + 1 FROM chat WHERE "channelId" = NEW."channelId"),
        1
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_chat_id
BEFORE INSERT ON chat
FOR EACH ROW
EXECUTE FUNCTION generate_chat_id();

-----------------------------------------------------------