ALTER TABLE connectors ADD COLUMN kind TEXT NOT NULL DEFAULT 'local';
--> statement-breakpoint
ALTER TABLE snapshots ADD COLUMN origin TEXT NOT NULL DEFAULT 'local';
--> statement-breakpoint
CREATE TABLE central_status(id INTEGER PRIMARY KEY CHECK(id=1), seen INTEGER NOT NULL);
