CREATE TABLE users(id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE, salt TEXT NOT NULL, password_hash TEXT NOT NULL, created INTEGER NOT NULL);
--> statement-breakpoint
CREATE TABLE sessions(token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), expires INTEGER NOT NULL);
--> statement-breakpoint
CREATE INDEX sessions_user ON sessions(user_id);
--> statement-breakpoint
CREATE TABLE rate_limits(bucket TEXT PRIMARY KEY, count INTEGER NOT NULL, expires INTEGER NOT NULL);
--> statement-breakpoint
CREATE TABLE connectors(user_id TEXT PRIMARY KEY REFERENCES users(id), token_hash TEXT NOT NULL UNIQUE, label TEXT NOT NULL, created INTEGER NOT NULL, seen INTEGER NOT NULL DEFAULT 0);
--> statement-breakpoint
CREATE TABLE snapshots(user_id TEXT NOT NULL REFERENCES users(id), mode TEXT NOT NULL, body TEXT NOT NULL, updated INTEGER NOT NULL, PRIMARY KEY(user_id,mode));
--> statement-breakpoint
CREATE TABLE operations(id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), connector_hash TEXT NOT NULL, method TEXT NOT NULL, path TEXT NOT NULL, data TEXT, status TEXT NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL, response TEXT, http_status INTEGER);
--> statement-breakpoint
CREATE INDEX ops_queue ON operations(user_id,connector_hash,status,created);
