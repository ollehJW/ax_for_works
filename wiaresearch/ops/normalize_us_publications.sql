BEGIN;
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
UPDATE wiaresearch.patents_us SET publication_number=publication_number
WHERE publication_number !~ '^US[0-9]{11}A[0-9]$' AND upper(kind_code) ~ '^A[0-9]$';
COMMIT;
