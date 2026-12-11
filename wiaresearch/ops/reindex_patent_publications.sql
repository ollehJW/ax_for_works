-- Rebuild the publication-month index entirely from locally stored public notices.
BEGIN;
WITH notices AS (
    SELECT q.*, regexp_replace(application_number,'[^0-9]','','g') AS normalized_number
    FROM wiaresearch.patent_publications q
    WHERE authority IN ('KR','US') AND kind_code LIKE 'A%' AND published_on IS NOT NULL
      AND filed_on IS NOT NULL AND application_number ~ '[0-9]'
), earliest AS (
    SELECT DISTINCT ON (authority,normalized_number) * FROM notices
    ORDER BY authority,normalized_number,published_on,publication_number
)
INSERT INTO wiaresearch.patents AS p
    (authority,application_number,application_number_raw,filed_on,first_published_on,disclosed_on,
     title,abstract,language,applicants,inventors,ipc_codes,ipc_subclasses,source,source_records)
SELECT authority,normalized_number,application_number,filed_on,published_on,published_on,
       title,abstract,CASE authority WHEN 'US' THEN 'en' ELSE 'ko' END,applicants,'{}',ipc_codes,
       ipc_subclasses,source,jsonb_build_object(publication_number,details)
FROM earliest
ON CONFLICT(authority,application_number) DO UPDATE SET disclosed_on=least(p.disclosed_on,excluded.disclosed_on)
WHERE p.disclosed_on IS DISTINCT FROM least(p.disclosed_on,excluded.disclosed_on);

SELECT wiaresearch.mark_publication_duplicates(authority,month_start) FROM (
    SELECT DISTINCT authority,date_trunc('month',disclosed_on)::date AS month_start
    FROM wiaresearch.patents WHERE disclosed_on IS NOT NULL
) months;
COMMIT;
