CREATE SCHEMA IF NOT EXISTS confluence_studio;
CREATE TABLE IF NOT EXISTS confluence_studio.connections (
    user_id text PRIMARY KEY REFERENCES platform.users(user_id) ON DELETE CASCADE,
    token bytea NOT NULL,
    confluence_user_key text NOT NULL,
    display_name text NOT NULL,
    connected_date timestamptz NOT NULL DEFAULT now(),
    last_verified_at timestamptz NOT NULL DEFAULT now()
);
COMMENT ON COLUMN confluence_studio.connections.token IS 'Fernet-encrypted Confluence personal access token';

CREATE TABLE IF NOT EXISTS confluence_studio.registered_spaces (
    user_id text NOT NULL REFERENCES confluence_studio.connections(user_id) ON DELETE CASCADE,
    confluence_user_key text NOT NULL,
    space_key text NOT NULL,
    name text NOT NULL,
    PRIMARY KEY (user_id, confluence_user_key, space_key)
);

CREATE TABLE IF NOT EXISTS confluence_studio.templates (
    user_id text NOT NULL REFERENCES confluence_studio.connections(user_id) ON DELETE CASCADE,
    confluence_user_key text NOT NULL,
    page_id text NOT NULL,
    version integer NOT NULL,
    blueprint jsonb NOT NULL,
    PRIMARY KEY (user_id, confluence_user_key, page_id)
);

CREATE TABLE IF NOT EXISTS confluence_studio.marketplace_templates (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id text NOT NULL REFERENCES platform.users(user_id) ON DELETE CASCADE,
    confluence_user_key text NOT NULL,
    source_id text NOT NULL,
    blueprint jsonb NOT NULL,
    publisher_name text NOT NULL,
    publisher_position text NOT NULL,
    publisher_team text NOT NULL,
    published_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, confluence_user_key, source_id)
);

CREATE TABLE IF NOT EXISTS confluence_studio.marketplace_imports (
    listing_id bigint NOT NULL REFERENCES confluence_studio.marketplace_templates(id) ON DELETE CASCADE,
    user_id text NOT NULL REFERENCES platform.users(user_id) ON DELETE CASCADE,
    PRIMARY KEY (listing_id, user_id)
);

INSERT INTO confluence_studio.marketplace_imports (listing_id,user_id)
SELECT m.id,t.user_id FROM confluence_studio.marketplace_templates m
JOIN confluence_studio.templates t ON t.page_id='m' || m.id::text
WHERE t.user_id<>m.user_id
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS confluence_studio.write_pages (
    page_id uuid PRIMARY KEY,
    user_id text NOT NULL REFERENCES confluence_studio.connections(user_id) ON DELETE CASCADE,
    confluence_user_key text NOT NULL,
    version integer NOT NULL DEFAULT 1,
    snapshot jsonb NOT NULL,
    receipt jsonb,
    confluence_page_id text GENERATED ALWAYS AS (substring(receipt->>'url' from '[?&]pageId=([0-9]+)')) STORED,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS write_pages_owner_time ON confluence_studio.write_pages (user_id,confluence_user_key,updated_at DESC);

CREATE TABLE IF NOT EXISTS confluence_studio.modification_chats (
    page_id uuid NOT NULL REFERENCES confluence_studio.write_pages(page_id) ON DELETE CASCADE,
    turn_no integer NOT NULL CHECK (turn_no > 0),
    user_message text NOT NULL,
    assistant_reply text NOT NULL,
    created_at timestamptz DEFAULT now(),
    PRIMARY KEY (page_id,turn_no)
);

CREATE TABLE IF NOT EXISTS confluence_studio.edit_pages (
    page_id uuid PRIMARY KEY,
    user_id text NOT NULL REFERENCES confluence_studio.connections(user_id) ON DELETE CASCADE,
    confluence_user_key text NOT NULL,
    version integer NOT NULL DEFAULT 1,
    snapshot jsonb NOT NULL,
    receipt jsonb,
    confluence_page_id text GENERATED ALWAYS AS (snapshot->>'target_id') STORED NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS edit_pages_owner_time ON confluence_studio.edit_pages (user_id,confluence_user_key,updated_at DESC);

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM information_schema.columns WHERE table_schema='confluence_studio'
                   AND table_name='modification_chats' AND column_name='edit_page_id') THEN
        ALTER TABLE confluence_studio.modification_chats
            DROP CONSTRAINT modification_chats_pkey,
            ADD COLUMN chat_id bigint GENERATED ALWAYS AS IDENTITY,
            ADD COLUMN edit_page_id uuid REFERENCES confluence_studio.edit_pages(page_id) ON DELETE CASCADE;
        ALTER TABLE confluence_studio.modification_chats
            ALTER COLUMN page_id DROP NOT NULL,
            ADD PRIMARY KEY (chat_id),
            ADD UNIQUE (page_id, turn_no),
            ADD UNIQUE (edit_page_id, turn_no),
            ADD CHECK (num_nonnulls(page_id, edit_page_id) = 1);
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS confluence_studio.user_activity (
    request_id uuid PRIMARY KEY,
    user_id text NOT NULL,
    action text NOT NULL,
    event_kind text NOT NULL CHECK (event_kind IN ('방문','작업')),
    started_at timestamptz NOT NULL,
    duration_ms bigint NOT NULL,
    http_status integer NOT NULL,
    outcome text NOT NULL
);
CREATE INDEX IF NOT EXISTS activity_area_time ON confluence_studio.user_activity (started_at,action);
CREATE INDEX IF NOT EXISTS activity_owner_time ON confluence_studio.user_activity (user_id,started_at);

CREATE TABLE IF NOT EXISTS confluence_studio.llm_token_usage (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id uuid NOT NULL,
    user_id text NOT NULL,
    action text NOT NULL,
    model text NOT NULL,
    called_at timestamptz NOT NULL,
    outcome text NOT NULL,
    input_tokens integer,
    output_tokens integer,
    total_tokens integer,
    cached_input_tokens integer,
    reasoning_tokens integer
);
CREATE INDEX IF NOT EXISTS llm_usage_time ON confluence_studio.llm_token_usage (called_at,model);
CREATE INDEX IF NOT EXISTS llm_usage_request ON confluence_studio.llm_token_usage (request_id);

-- Studio operations: independent completion receipts survive removal of personal history.
ALTER TABLE confluence_studio.llm_token_usage ADD COLUMN IF NOT EXISTS operation text;
CREATE TABLE IF NOT EXISTS confluence_studio.page_completions (
    kind text NOT NULL CHECK (kind IN ('create','edit')),
    work_id uuid NOT NULL,
    user_id text NOT NULL,
    title text NOT NULL,
    completed_at timestamptz NOT NULL,
    chat_count integer NOT NULL,
    PRIMARY KEY (kind, work_id)
);
CREATE INDEX IF NOT EXISTS page_completions_time ON confluence_studio.page_completions(completed_at);
CREATE OR REPLACE FUNCTION confluence_studio.capture_page_completion() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO confluence_studio.page_completions(kind,work_id,user_id,title,completed_at,chat_count)
    VALUES (TG_ARGV[0],NEW.page_id,NEW.user_id,NEW.receipt->>'title',
            coalesce((NEW.receipt->>'published_at')::timestamptz, NEW.updated_at),
            (SELECT count(*) FROM confluence_studio.modification_chats t WHERE
                CASE WHEN TG_ARGV[0]='create' THEN t.page_id ELSE t.edit_page_id END=NEW.page_id))
    ON CONFLICT DO NOTHING;
    RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER record_write_completion AFTER UPDATE OF receipt ON confluence_studio.write_pages
    FOR EACH ROW WHEN (OLD.receipt IS NULL AND NEW.receipt IS NOT NULL)
    EXECUTE FUNCTION confluence_studio.capture_page_completion('create');
CREATE OR REPLACE TRIGGER record_edit_completion AFTER UPDATE OF receipt ON confluence_studio.edit_pages
    FOR EACH ROW WHEN (OLD.receipt IS NULL AND NEW.receipt IS NOT NULL)
    EXECUTE FUNCTION confluence_studio.capture_page_completion('edit');
INSERT INTO confluence_studio.page_completions(kind,work_id,user_id,title,completed_at,chat_count)
SELECT 'create',page_id,user_id,receipt->>'title',coalesce((receipt->>'published_at')::timestamptz,updated_at),
       (SELECT count(*) FROM confluence_studio.modification_chats t WHERE t.page_id=h.page_id)
FROM confluence_studio.write_pages h WHERE receipt IS NOT NULL
UNION ALL
SELECT 'edit',page_id,user_id,receipt->>'title',coalesce((receipt->>'published_at')::timestamptz,updated_at),
       (SELECT count(*) FROM confluence_studio.modification_chats t WHERE t.edit_page_id=h.page_id)
FROM confluence_studio.edit_pages h WHERE receipt IS NOT NULL
ON CONFLICT DO NOTHING;
