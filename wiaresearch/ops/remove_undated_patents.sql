-- Run after reindex_patent_publications.sql has recovered the date from stored notices.
BEGIN;
SET LOCAL statement_timeout = '3min';
LOCK TABLE wiaresearch.patents IN SHARE ROW EXCLUSIVE MODE;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM wiaresearch.patents p
        WHERE p.disclosed_on IS NULL AND (
            EXISTS (SELECT 1 FROM jsonb_each(p.source_records) r WHERE r.value->>'openDate' ~ '[1-9]')
            OR EXISTS (
                SELECT 1 FROM wiaresearch.patent_publications q
                WHERE q.authority=p.authority AND q.kind_code LIKE 'A%' AND q.published_on IS NOT NULL
                  AND regexp_replace(q.application_number,'[^0-9]','','g')=p.application_number
            )
        )
    ) THEN
        RAISE EXCEPTION 'Recover dates from the stored public notices before cleanup';
    END IF;
END;
$$;

CREATE TEMP TABLE affected_filing_months ON COMMIT DROP AS
SELECT DISTINCT p.authority,date_trunc('month',p.filed_on)::date AS month_start
FROM wiaresearch.patents p JOIN wiaresearch.patents missing ON missing.patent_id=p.duplicate_of
WHERE p.disclosed_on IS NOT NULL AND missing.disclosed_on IS NULL;

UPDATE wiaresearch.patents p SET duplicate_of=NULL
FROM wiaresearch.patents missing
WHERE p.disclosed_on IS NOT NULL AND p.duplicate_of=missing.patent_id AND missing.disclosed_on IS NULL;

DELETE FROM wiaresearch.patents WHERE disclosed_on IS NULL;
SELECT wiaresearch.mark_monthly_patent_duplicates(authority,month_start) FROM affected_filing_months;
ALTER TABLE wiaresearch.patents ALTER COLUMN disclosed_on SET NOT NULL;
COMMIT;
