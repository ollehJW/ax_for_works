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

ALTER TABLE wiaresearch.papers
    ADD COLUMN IF NOT EXISTS pwc_id text,
    ADD COLUMN IF NOT EXISTS citation_count integer,
    ADD COLUMN IF NOT EXISTS topic_names text[],
    ADD COLUMN IF NOT EXISTS pwc_thumbnail text,
    ADD COLUMN IF NOT EXISTS pwc_excerpt text;
CREATE UNIQUE INDEX IF NOT EXISTS papers_pwc_id ON wiaresearch.papers(pwc_id);

CREATE TABLE IF NOT EXISTS wiaresearch.subjects (
    subject_id text PRIMARY KEY,
    parent_id text REFERENCES wiaresearch.subjects(subject_id),
    name text NOT NULL,
    pwc_task_id text UNIQUE,
    description text,
    image_url text,
    image_credit text,
    paper_count integer,
    benchmark_count integer,
    sort_index integer NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS wiaresearch.subject_papers (
    subject_id text REFERENCES wiaresearch.subjects,
    paper_id text REFERENCES wiaresearch.papers,
    PRIMARY KEY(subject_id,paper_id)
);
CREATE TABLE IF NOT EXISTS wiaresearch.subject_cache (
    subject_id text REFERENCES wiaresearch.subjects,
    query_key text NOT NULL,
    result jsonb NOT NULL,
    fetched_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(subject_id,query_key)
);

CREATE TABLE IF NOT EXISTS wiaresearch.paper_thumbnails (
    paper_id text PRIMARY KEY REFERENCES wiaresearch.papers ON DELETE CASCADE,
    source_url text NOT NULL,
    content_type text NOT NULL,
    image_data bytea NOT NULL CHECK (octet_length(image_data) > 0),
    cached_at timestamptz NOT NULL DEFAULT now()
);

-- papers.media and papers.thumbnail associate each Daily Papers card with its files.
CREATE TABLE IF NOT EXISTS wiaresearch.daily_media_files (
    source_url text PRIMARY KEY,
    file_name text NOT NULL UNIQUE,
    content_type text NOT NULL,
    byte_size bigint NOT NULL CHECK (byte_size > 0),
    cached_at timestamptz NOT NULL DEFAULT now()
);

CREATE OR REPLACE VIEW wiaresearch.recent_trending AS
SELECT * FROM wiaresearch.trending
WHERE edition_date BETWEEN (now() AT TIME ZONE 'Asia/Seoul')::date - 6
                       AND (now() AT TIME ZONE 'Asia/Seoul')::date;

CREATE TABLE IF NOT EXISTS wiaresearch.search_paper (
    search_id uuid PRIMARY KEY,
    user_id text NOT NULL,
    conditions jsonb NOT NULL,
    event_time timestamp NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Seoul')
);
CREATE TABLE IF NOT EXISTS wiaresearch.view_paper (
    event_id uuid PRIMARY KEY REFERENCES wiaresearch.paper_views,
    search_id uuid NOT NULL REFERENCES wiaresearch.search_paper,
    user_id text NOT NULL,
    paper_id text NOT NULL REFERENCES wiaresearch.papers,
    event_time timestamp NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Seoul')
);
ALTER TABLE wiaresearch.paper_downloads ADD COLUMN IF NOT EXISTS search_id uuid REFERENCES wiaresearch.search_paper;

CREATE TABLE IF NOT EXISTS wiaresearch.arxiv_categories (
    code text PRIMARY KEY,
    name text NOT NULL,
    description text NOT NULL,
    group_id text NOT NULL,
    group_name text NOT NULL,
    archive_id text NOT NULL,
    archive_name text NOT NULL
);

CREATE TABLE IF NOT EXISTS wiaresearch.storage (
    user_id text NOT NULL,
    paper_id text NOT NULL REFERENCES wiaresearch.papers,
    saved_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(user_id,paper_id)
);
CREATE INDEX IF NOT EXISTS storage_recent ON wiaresearch.storage(user_id,saved_at DESC,paper_id);

ALTER TABLE wiaresearch.view_paper ALTER COLUMN search_id DROP NOT NULL;
ALTER TABLE wiaresearch.view_paper ADD COLUMN IF NOT EXISTS source text;
UPDATE wiaresearch.view_paper SET source='search' WHERE source IS NULL AND search_id IS NOT NULL;
INSERT INTO wiaresearch.view_paper(event_id,user_id,paper_id,event_time)
SELECT v.event_id,v.user_id,v.paper_id,v.event_time FROM wiaresearch.paper_views v
WHERE NOT EXISTS (SELECT 1 FROM wiaresearch.view_paper p WHERE p.event_id=v.event_id)
ON CONFLICT DO NOTHING;
CREATE INDEX IF NOT EXISTS view_paper_readers ON wiaresearch.view_paper(paper_id,user_id);

CREATE TABLE IF NOT EXISTS wiaresearch.paper_report (
    paper_id text PRIMARY KEY REFERENCES wiaresearch.papers,
    status text NOT NULL CHECK (status IN ('generating','ready','failed')),
    model text NOT NULL,
    html text,
    created_at timestamptz,
    CHECK ((status='ready') = (html IS NOT NULL))
);

ALTER TABLE wiaresearch.paper_report ADD COLUMN IF NOT EXISTS generated_by text;
CREATE TABLE IF NOT EXISTS wiaresearch.report_reuse (
    event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id text NOT NULL,
    paper_id text NOT NULL REFERENCES wiaresearch.papers,
    event_time timestamp NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Seoul')
);

CREATE TABLE IF NOT EXISTS wiaresearch.paper_report_history (
    user_id text NOT NULL,
    paper_id text NOT NULL REFERENCES wiaresearch.papers(paper_id),
    requested_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, paper_id)
);
CREATE INDEX IF NOT EXISTS paper_report_history_recent
    ON wiaresearch.paper_report_history(user_id, requested_at DESC, paper_id);

CREATE TABLE IF NOT EXISTS wiaresearch.llm_usage (
    request_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id text NOT NULL,
    action text NOT NULL,
    paper_id text REFERENCES wiaresearch.papers(paper_id),
    model text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    completed_at timestamptz,
    status text NOT NULL DEFAULT 'started',
    input_tokens integer,
    output_tokens integer,
    total_tokens integer,
    cached_input_tokens integer
);
CREATE INDEX IF NOT EXISTS llm_usage_action_time ON wiaresearch.llm_usage(action, started_at);
CREATE INDEX IF NOT EXISTS llm_usage_user_time ON wiaresearch.llm_usage(user_id, started_at);

CREATE TABLE IF NOT EXISTS wiaresearch.patent_publications (
    authority text NOT NULL,
    publication_number text NOT NULL,
    kind_code text NOT NULL,
    published_on date NOT NULL,
    application_number text,
    filed_on date,
    title text,
    abstract text,
    applicants text[] NOT NULL,
    ipc_codes text[] NOT NULL,
    ipc_subclasses text[] NOT NULL,
    details jsonb NOT NULL DEFAULT '{}',
    source text NOT NULL,
    PRIMARY KEY (authority, publication_number, kind_code)
) PARTITION BY LIST (authority);
CREATE TABLE IF NOT EXISTS wiaresearch.patents_kr PARTITION OF wiaresearch.patent_publications FOR VALUES IN ('KR');
CREATE TABLE IF NOT EXISTS wiaresearch.patents_us PARTITION OF wiaresearch.patent_publications FOR VALUES IN ('US');
CREATE TABLE IF NOT EXISTS wiaresearch.patents_wo PARTITION OF wiaresearch.patent_publications FOR VALUES IN ('WO');
CREATE INDEX IF NOT EXISTS patent_publications_ipc ON wiaresearch.patent_publications USING gin (ipc_subclasses);
CREATE INDEX IF NOT EXISTS patent_publications_date ON wiaresearch.patent_publications (published_on);

CREATE TABLE IF NOT EXISTS wiaresearch.patents (
    patent_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    authority text NOT NULL,
    application_number text NOT NULL,
    application_number_raw text NOT NULL,
    filed_on date NOT NULL,
    first_published_on date,
    disclosed_on date NOT NULL,
    registered_on date,
    title text, abstract text, language text,
    applicants text[] NOT NULL, inventors text[] NOT NULL,
    ipc_codes text[] NOT NULL, ipc_subclasses text[] NOT NULL,
    family_id text, priority_claims jsonb,
    source text NOT NULL DEFAULT 'KIPRISPlus',
    source_records jsonb NOT NULL,
    first_seen_at timestamptz NOT NULL DEFAULT now(),
    last_checked_at timestamptz NOT NULL DEFAULT now(),
    detail_fetched_at timestamptz,
    UNIQUE(authority, application_number)
);
CREATE INDEX IF NOT EXISTS patents_filed ON wiaresearch.patents(authority, filed_on);
CREATE INDEX IF NOT EXISTS patents_ipc ON wiaresearch.patents USING gin(ipc_subclasses);

CREATE TABLE IF NOT EXISTS wiaresearch.patent_collection_runs (
    authority text NOT NULL, filing_month date NOT NULL, checked_at timestamptz NOT NULL DEFAULT now(),
    candidates integer NOT NULL, matched_applications integer NOT NULL,
    PRIMARY KEY(authority, filing_month)
);

ALTER TABLE wiaresearch.patents
    ADD COLUMN IF NOT EXISTS claims_text text,
    ADD COLUMN IF NOT EXISTS description_text text,
    ADD COLUMN IF NOT EXISTS specification_url text;

CREATE TABLE IF NOT EXISTS wiaresearch.patent_figure_sets (
    patent_id bigint PRIMARY KEY REFERENCES wiaresearch.patents ON DELETE CASCADE,
    source_url text NOT NULL
);
CREATE TABLE IF NOT EXISTS wiaresearch.patent_figures (
    patent_id bigint NOT NULL REFERENCES wiaresearch.patent_figure_sets ON DELETE CASCADE,
    ordinal integer NOT NULL, label text NOT NULL, page_number integer NOT NULL,
    image_data bytea NOT NULL,
    PRIMARY KEY (patent_id, ordinal)
);

ALTER TABLE wiaresearch.patents ADD COLUMN IF NOT EXISTS duplicate_of bigint
    REFERENCES wiaresearch.patents(patent_id);
ALTER TABLE wiaresearch.patent_collection_runs ADD COLUMN IF NOT EXISTS retained_applications integer;

CREATE OR REPLACE FUNCTION wiaresearch.mark_monthly_patent_duplicates(office text, month_start date)
RETURNS integer LANGUAGE plpgsql AS $$
DECLARE retained integer;
BEGIN
    WITH normalized AS (
        SELECT patent_id, filed_on, application_number,
            lower(trim(regexp_replace(title, '[[:space:]]+', ' ', 'g'))) AS title_key,
            ARRAY(SELECT DISTINCT lower(trim(regexp_replace(applicant, '[[:space:]]+', ' ', 'g'))) AS name
                  FROM unnest(applicants) applicant WHERE applicant ~ '[^[:space:]]' ORDER BY name) AS names
        FROM wiaresearch.patents WHERE authority=office
          AND filed_on>=month_start AND filed_on<month_start+interval '1 month'
    ), ranked AS (
        SELECT patent_id, CASE WHEN title_key<>'' AND cardinality(names)>0 THEN
            nullif(first_value(patent_id) OVER (
                PARTITION BY title_key,names ORDER BY filed_on,application_number,patent_id),patent_id)
            END AS representative
        FROM normalized
    )
    UPDATE wiaresearch.patents p SET duplicate_of=r.representative FROM ranked r
        WHERE r.patent_id=p.patent_id AND p.duplicate_of IS DISTINCT FROM r.representative;

    SELECT count(*) INTO retained FROM wiaresearch.patents WHERE authority=office
        AND filed_on>=month_start AND filed_on<month_start+interval '1 month' AND duplicate_of IS NULL;
    RETURN retained;
END;
$$;

ALTER TABLE wiaresearch.patent_collection_runs
    ADD COLUMN IF NOT EXISTS search_source text NOT NULL DEFAULT 'KIPRISPlus',
    ADD COLUMN IF NOT EXISTS source_query jsonb;

-- Public application notices (KR openDate), excluding grant-only announcements.
ALTER TABLE wiaresearch.patents
    ADD COLUMN IF NOT EXISTS disclosed_on date,
    ADD COLUMN IF NOT EXISTS publication_duplicate_of bigint REFERENCES wiaresearch.patents(patent_id);
CREATE INDEX IF NOT EXISTS patent_disclosure_dates ON wiaresearch.patents(authority,disclosed_on);
CREATE TABLE IF NOT EXISTS wiaresearch.patent_publication_runs (
    authority text NOT NULL, publication_month date NOT NULL,
    candidates integer NOT NULL, matched_applications integer NOT NULL, retained_applications integer NOT NULL,
    checked_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(authority, publication_month)
);

CREATE OR REPLACE FUNCTION wiaresearch.mark_publication_duplicates(office text, month_start date)
RETURNS integer LANGUAGE plpgsql AS $$
DECLARE retained integer;
BEGIN
    WITH normalized AS (
        SELECT patent_id, disclosed_on, application_number,
            lower(trim(regexp_replace(title, '[[:space:]]+', ' ', 'g'))) AS title_key,
            ARRAY(SELECT DISTINCT lower(trim(regexp_replace(applicant, '[[:space:]]+', ' ', 'g'))) AS name
                  FROM unnest(applicants) applicant WHERE applicant ~ '[^[:space:]]' ORDER BY name) AS names
        FROM wiaresearch.patents WHERE authority=office
          AND disclosed_on>=month_start AND disclosed_on<month_start+interval '1 month'
    ), ranked AS (
        SELECT patent_id, CASE WHEN title_key<>'' AND cardinality(names)>0 THEN
            nullif(first_value(patent_id) OVER (
                PARTITION BY title_key,names ORDER BY disclosed_on,application_number,patent_id),patent_id)
            END AS representative
        FROM normalized
    )
    UPDATE wiaresearch.patents p SET publication_duplicate_of=r.representative FROM ranked r
        WHERE r.patent_id=p.patent_id AND p.publication_duplicate_of IS DISTINCT FROM r.representative;

    SELECT count(*) INTO retained FROM wiaresearch.patents WHERE authority=office
        AND disclosed_on>=month_start AND disclosed_on<month_start+interval '1 month' AND publication_duplicate_of IS NULL;
    RETURN retained;
END;
$$;

ALTER TABLE wiaresearch.patents ADD COLUMN IF NOT EXISTS us_document jsonb;

CREATE OR REPLACE FUNCTION wiaresearch.normalize_us_publication() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE compact text;
BEGIN
    compact := regexp_replace(upper(NEW.publication_number),'[[:space:]/-]','','g');
    IF compact ~ '^(US)?[0-9]{11}(A[0-9])?$' AND upper(NEW.kind_code) ~ '^A[0-9]$' THEN
        IF compact ~ 'A[0-9]$' AND right(compact,2) <> upper(NEW.kind_code) THEN
            RAISE EXCEPTION 'Conflicting publication kind code';
        END IF;
        NEW.kind_code := upper(NEW.kind_code);
        NEW.publication_number := 'US' || substring(compact from '[0-9]{11}') || NEW.kind_code;
    END IF;
    RETURN NEW;
END;
$$;
CREATE OR REPLACE TRIGGER normalize_us_publication
BEFORE INSERT OR UPDATE OF publication_number,kind_code ON wiaresearch.patents_us
FOR EACH ROW EXECUTE FUNCTION wiaresearch.normalize_us_publication();

CREATE TABLE IF NOT EXISTS wiaresearch.google_patent_candidates (
    publication_number text PRIMARY KEY,
    published_on date NOT NULL,
    title text NOT NULL,
    search_result jsonb NOT NULL,
    collected_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS google_patent_candidates_month
    ON wiaresearch.google_patent_candidates (published_on);

ALTER TABLE wiaresearch.google_patent_candidates
    ADD COLUMN IF NOT EXISTS verification_status text NOT NULL DEFAULT 'pending',
    ADD COLUMN IF NOT EXISTS attempts integer NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS checked_at timestamptz,
    ADD COLUMN IF NOT EXISTS next_check_at timestamptz DEFAULT now(),
    ADD COLUMN IF NOT EXISTS verified_ipc text[];
CREATE INDEX IF NOT EXISTS google_patent_candidates_next_check
    ON wiaresearch.google_patent_candidates(next_check_at,publication_number) WHERE next_check_at IS NOT NULL;

CREATE TABLE IF NOT EXISTS wiaresearch.google_patent_search_weeks (
    publication_month date NOT NULL,
    start_day integer NOT NULL,
    root_count integer,
    refresh_before double precision NOT NULL DEFAULT 0,
    next_search_at timestamptz NOT NULL DEFAULT now(),
    needs_probe boolean NOT NULL DEFAULT false,
    PRIMARY KEY (publication_month, start_day)
);
