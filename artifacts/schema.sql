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
    "channelId" INTEGER NOT NULL GENERATED ALWAYS AS IDENTITY,
    "channelUrl" VARCHAR(255) UNIQUE,
    "channelName" VARCHAR(128)
);
ALTER TABLE 
    "channel" ADD PRIMARY KEY("channelId");

-----------------------------------------------------------

CREATE TABLE "chat"(
    "channelId" INTEGER,
    "chatId"    INTEGER,
    "previewText" VARCHAR(64)
);
ALTER TABLE
    "chat" ADD PRIMARY KEY("channelId", "chatId"); 
ALTER TABLE
    "chat" ADD CONSTRAINT "chat_channel_foreign" FOREIGN KEY("channelId") REFERENCES "channel"("channelId")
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
    "messageSerial" INTEGER,
    "msgtype" SMALLINT,
    "messageText" TEXT
);
ALTER TABLE 
    "conversation" ADD PRIMARY KEY("channelId", "chatId", "messageSerial");
ALTER TABLE 
    "conversation" ADD CONSTRAINT "conversation_chat_foreign" FOREIGN KEY("channelId", "chatId")
        REFERENCES "chat"("channelId", "chatId")
        MATCH SIMPLE ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE 
    "conversation" ADD CONSTRAINT "conversation_msgtype" FOREIGN KEY("msgtype") REFERENCES "msgtype"("msgtype")
    MATCH SIMPLE ON DELETE CASCADE ON UPDATE CASCADE;

-- TRIGGER ON CONVERSATION
CREATE OR REPLACE FUNCTION generate_message_serial()
RETURNS TRIGGER AS $$
BEGIN
    -- get max serial
    NEW.messageSerial := COALESCE(
        (SELECT MAX(messageSerial) + 1 FROM conversation WHERE channelId = NEW.channelId AND chatId = NEW.chatId),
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
