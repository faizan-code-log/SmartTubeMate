/**
\l                  -- to list all db's
\connect db_name    -- to connect to a specific db

**/

INSERT INTO status (status, description)
VALUES
(0, 'Ingestion'),
(1, 'Download'),
(2, 'Transcription'),
(3, 'Delete');
