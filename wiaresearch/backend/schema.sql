CREATE SCHEMA IF NOT EXISTS wiaresearch;
CREATE TABLE IF NOT EXISTS wiaresearch.papers (
    paper_id text PRIMARY KEY,
    title text NOT NULL,
    abstract text,
    authors text[] NOT NULL DEFAULT '{}',
    published_at timestamptz,
    organization text,
    media text,
    thumbnail text,
    submitter text,
    avatar text
);
CREATE TABLE IF NOT EXISTS wiaresearch.trending (
    edition_date date NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    paper_id text NOT NULL REFERENCES wiaresearch.papers,
    collected_at timestamptz NOT NULL,
    PRIMARY KEY (edition_date, paper_id),
    UNIQUE (edition_date, position)
);
CREATE TABLE IF NOT EXISTS wiaresearch.paper_views (
    event_id uuid PRIMARY KEY,
    user_id text NOT NULL,
    paper_id text NOT NULL REFERENCES wiaresearch.papers,
    event_time timestamp NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Seoul')
);
CREATE TABLE IF NOT EXISTS wiaresearch.paper_downloads (
    event_id uuid PRIMARY KEY,
    user_id text NOT NULL,
    paper_id text NOT NULL REFERENCES wiaresearch.papers,
    event_time timestamp NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Seoul')
);
CREATE INDEX IF NOT EXISTS paper_views_paper_time ON wiaresearch.paper_views (paper_id,event_time);
CREATE INDEX IF NOT EXISTS paper_downloads_paper_time ON wiaresearch.paper_downloads (paper_id,event_time);
