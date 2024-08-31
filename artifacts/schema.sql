CREATE TABLE "status"(
    "status" INTEGER NOT NULL,
    "description" VARCHAR(255) NOT NULL
);
ALTER TABLE
    "status" ADD PRIMARY KEY("status");

    
CREATE TABLE "ingested"(
    "id" INTEGER NOT NULL GENERATED ALWAYS AS IDENTITY,
    "title" VARCHAR(255) NOT NULL,
    "url" VARCHAR(255) NOT NULL,
    "uploadDate" DATE NOT NULL,
    "insertDate" DATE NOT NULL,
    "status" INTEGER NOT NULL
);
ALTER TABLE
    "ingested" ADD PRIMARY KEY("id");
ALTER TABLE
    "ingested" ADD CONSTRAINT "ingested_url_unique" UNIQUE("url");
ALTER TABLE
    "ingested" ADD CONSTRAINT "ingested_status_foreign" FOREIGN KEY("status") REFERENCES "status"("status")
    MATCH SIMPLE ON DELETE CASCADE ON UPDATE CASCADE;