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

CREATE TABLE IF NOT EXISTS confluence_studio.work_history (
    user_id text NOT NULL REFERENCES confluence_studio.connections(user_id) ON DELETE CASCADE,
    confluence_user_key text NOT NULL,
    work_id uuid NOT NULL,
    version integer NOT NULL DEFAULT 1,
    snapshot jsonb NOT NULL,
    receipt jsonb,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, confluence_user_key, work_id)
);

CREATE TABLE IF NOT EXISTS confluence_studio.user_activity (
    request_id uuid PRIMARY KEY,
    user_id text NOT NULL,
    action text NOT NULL,
    started_at timestamptz NOT NULL,
    duration_ms bigint NOT NULL,
    http_status integer NOT NULL,
    outcome text NOT NULL
);
CREATE INDEX IF NOT EXISTS user_activity_time ON confluence_studio.user_activity (started_at,action);
CREATE INDEX IF NOT EXISTS user_activity_user_time ON confluence_studio.user_activity (user_id,started_at);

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
