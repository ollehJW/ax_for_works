CREATE TABLE IF NOT EXISTS wiaresearch.us_patent_html (
    publication_number text PRIMARY KEY,
    patent_id bigint NOT NULL REFERENCES wiaresearch.patents(patent_id),
    published_on date NOT NULL,
    patent_link text NOT NULL,
    cpc_codes text[] NOT NULL,
    document jsonb NOT NULL,
    fetched_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS us_patent_html_application
    ON wiaresearch.us_patent_html (patent_id, published_on, publication_number);

CREATE OR REPLACE VIEW wiaresearch.patent_trend_entries AS
SELECT p.*, h.publication_number AS html_publication, h.cpc_codes
FROM wiaresearch.patents p
LEFT JOIN LATERAL (
    SELECT u.publication_number,u.cpc_codes
    FROM wiaresearch.us_patent_html u
    WHERE u.patent_id=p.patent_id AND u.published_on=p.disclosed_on
    ORDER BY u.publication_number LIMIT 1
) h ON p.authority='US';

-- A completed zero-page set is distinct from a publication still awaiting extraction.
CREATE TABLE IF NOT EXISTS wiaresearch.us_drawing_imports (
    publication_number text PRIMARY KEY REFERENCES wiaresearch.us_patent_html(publication_number),
    completed_at timestamptz,
    sheet_count integer,
    image_bytes bigint,
    thumbnail bytea,
    attempts integer NOT NULL DEFAULT 0,
    retry_at timestamptz,
    last_error text
);

ALTER TABLE wiaresearch.patent_figures ALTER COLUMN image_data DROP NOT NULL;
