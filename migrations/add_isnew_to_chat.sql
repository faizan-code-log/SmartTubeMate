-- Migration: Add isNew column to chat table
-- This column tracks whether a chat is new (has no messages)
-- Defaults to true for new chats, set to false when first message is added

-- Add the isNew column with default value true
ALTER TABLE "chat" 
ADD COLUMN IF NOT EXISTS "isNew" BOOLEAN NOT NULL DEFAULT true;

-- Update existing chats: if they have messages, set isNew to false
UPDATE "chat" c
SET "isNew" = false
WHERE EXISTS (
    SELECT 1 
    FROM "conversation" conv 
    WHERE conv."channelId" = c."channelId" 
    AND conv."chatId" = c."id"
);

-- Add comment for documentation
COMMENT ON COLUMN "chat"."isNew" IS 'Indicates if chat is new (has no messages). Set to false when first message is added.';

