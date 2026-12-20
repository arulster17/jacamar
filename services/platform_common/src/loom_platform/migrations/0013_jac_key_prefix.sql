-- The API key tag `jac_sk_` (docs/phase1-contracts.md §3 and §5; docs/PLAN.md, Decisions,
-- "The Jacamar rename, option A (2026-12-20)").
--
-- Who needs it and why: the owner decided on 2026-12-20 that API keys are
-- `jac_sk_<12 base62>_<40 base62>` (`loom_platform.apikeys.KEY_TAG`) and that old
-- `loom_sk_` keys are not accepted ("do not allow old loom keys"; the option chosen for
-- the old rows: "Revoke old rows, jac-only rule"). 0002's CHECK allows only `loom_sk_`
-- prefixes, so without this migration every new key's INSERT (the web app's keys and
-- playground keys, `loom_platform.testing.create_api_key`, the acceptance drivers) fails.
-- The gateway already refuses a `loom_sk_` bearer token at its format check, before any
-- cache or database lookup; this migration makes the database say the same:
--
-- 1. Every unrevoked `loom_sk_` row is revoked now. None then shows as active on the keys
--    page, and the playground never reuses one (a key rebuilt from a `loom_sk_` prefix
--    fails the format check). Each revoke fires 0002's NOTIFY trigger, as a revoke from
--    the web app does. No row is deleted: `usage_events` (0004) and `usage_posted_key`
--    (0008) reference `api_keys (id)` with no ON DELETE, so old rows stay as revoked
--    history.
-- 2. 0002's CHECK is replaced by one that allows a `jac_sk_` prefix, or a `loom_sk_` one
--    only on a revoked row. So no live `loom_sk_` row can exist (clearing `revoked_at` on
--    one fails), and a later UPDATE of an old revoked row (the web app's revoke, the
--    playground's expiry and sign-out revokes, the M1 driver's limit update) still passes
--    the CHECK, which Postgres runs on every new row version.
-- 3. A trigger refuses any prefix that is not `jac_sk_` + 12 base62 characters on every
--    INSERT, and on an UPDATE that changes the prefix: a new row is `jac_sk_`, revoked or
--    not.
--
-- Facts that follow from it: a web process of the release before this one, still running
-- between this migration and its restart, cannot make a key (its `loom_sk_` INSERT is
-- refused); and a release older than this migration fails at its migrate step ("database
-- has migrations this code does not: [13]").
--
-- The lock comes first: the UPDATE alone takes ROW EXCLUSIVE, which does not block an
-- INSERT, so a web process of the release before this one (loom-deploy migrates before
-- it restarts the services) could commit a live `loom_sk_` row after the UPDATE's snapshot
-- and before the ALTER TABLE, and the new CHECK's validation would then fail the migrate
-- step. ACCESS EXCLUSIVE from the start (not a weaker lock raised later by the ALTER
-- TABLE) also leaves no lock upgrade to deadlock on. The table is small and the
-- transaction short, so the lock is brief; it ends with the migration's transaction.

LOCK TABLE api_keys IN ACCESS EXCLUSIVE MODE;

UPDATE api_keys SET revoked_at = now()
WHERE revoked_at IS NULL AND prefix ~ '^loom_sk_';

-- 0002 declared the CHECK on the column, so Postgres named it <table>_<column>_check.
ALTER TABLE api_keys DROP CONSTRAINT api_keys_prefix_check;

ALTER TABLE api_keys ADD CONSTRAINT api_keys_prefix_jac_check CHECK (
    prefix ~ '^jac_sk_[0-9A-Za-z]{12}$'
    OR (prefix ~ '^loom_sk_[0-9A-Za-z]{12}$' AND revoked_at IS NOT NULL)
);

CREATE FUNCTION loom_api_keys_prefix_jac_only() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.prefix !~ '^jac_sk_[0-9A-Za-z]{12}$' THEN
        RAISE EXCEPTION 'api_keys.prefix must be jac_sk_ and 12 base62 characters (migration 0013)'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER api_keys_prefix_jac_only_insert
    BEFORE INSERT ON api_keys
    FOR EACH ROW EXECUTE FUNCTION loom_api_keys_prefix_jac_only();

CREATE TRIGGER api_keys_prefix_jac_only_update
    BEFORE UPDATE OF prefix ON api_keys
    FOR EACH ROW WHEN (NEW.prefix IS DISTINCT FROM OLD.prefix)
    EXECUTE FUNCTION loom_api_keys_prefix_jac_only();

-- New functions get EXECUTE for the runtime group role (0011's rule).
DO $$
DECLARE
    r text := current_setting('loom.runtime_role', true);
BEGIN
    IF r IS NULL OR r = '' THEN
        RAISE EXCEPTION 'loom.runtime_role is not set: apply migrations with loom-migrate'
            USING ERRCODE = 'invalid_parameter_value';
    END IF;
    EXECUTE format('GRANT EXECUTE ON FUNCTION loom_api_keys_prefix_jac_only() TO %I', r);
END $$;
