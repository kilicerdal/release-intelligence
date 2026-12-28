CREATE TABLE IF NOT EXISTS analyses (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 created timestamptz NOT NULL DEFAULT now(),
 snapshot jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 analysis bigint NOT NULL REFERENCES analyses(id),
 created timestamptz NOT NULL DEFAULT clock_timestamp(),
 reviewer text NOT NULL,
 outcome text NOT NULL CHECK(outcome IN ('Hold','Approve')),
 rationale text NOT NULL,
 assessment text NOT NULL
);
CREATE TABLE IF NOT EXISTS recommendations (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 analysis bigint NOT NULL REFERENCES analyses(id),
 created timestamptz NOT NULL DEFAULT now(),
 payload jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS artifacts (
 analysis bigint NOT NULL REFERENCES analyses(id),
 name text NOT NULL,
 content bytea NOT NULL,
 sha256 text NOT NULL,
 PRIMARY KEY (analysis, name)
);
ALTER TABLE analyses ADD COLUMN IF NOT EXISTS project text NOT NULL DEFAULT 'northstar';
ALTER TABLE analyses ADD COLUMN IF NOT EXISTS delivery text;
ALTER TABLE analyses ADD COLUMN IF NOT EXISTS expired timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS delivery_once ON analyses(project, delivery);
ALTER TABLE decisions ADD COLUMN IF NOT EXISTS context jsonb NOT NULL DEFAULT '{}';
CREATE TABLE IF NOT EXISTS jobs (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 analysis bigint NOT NULL REFERENCES analyses(id),
 state text NOT NULL DEFAULT 'pending',
 attempts int NOT NULL DEFAULT 0,
 updated timestamptz NOT NULL DEFAULT now(),
 UNIQUE(analysis)
);

-- A narrow queue index avoids loading snapshots, test output and artifact blobs
-- to list reviews. New entries are written last in the ingestion transaction.
CREATE TABLE IF NOT EXISTS review_cards (
 analysis bigint PRIMARY KEY REFERENCES analyses(id) ON DELETE CASCADE,
 scope jsonb NOT NULL,
 sequence_no bigint NOT NULL,
 attempt int NOT NULL,
 created timestamptz NOT NULL,
 ended timestamptz,
 runtime text,
 details jsonb NOT NULL,
 invalidated boolean NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS review_cards_sequence
 ON review_cards(scope,sequence_no DESC,attempt DESC,analysis DESC);
CREATE INDEX IF NOT EXISTS latest_decision ON decisions(analysis,id DESC);

-- Preserve the original scope and order even if the latest snapshot is damaged.
-- Moving that run into another scope could make an older candidate look current.
CREATE OR REPLACE VIEW review_runs AS
 SELECT a.*,
   coalesce(c.scope,jsonb_build_array(project,
    CASE WHEN snapshot ? 'github' THEN 'github' WHEN snapshot ? 'custom' THEN 'custom' ELSE 'demo' END,
    coalesce(snapshot#>>'{github,repo}',snapshot#>>'{custom,repo}','northstar/transactions'),
    coalesce(snapshot#>>'{github,number}',snapshot#>>'{custom,number}','184'))) AS scope,
   (c.analysis IS NULL AND coalesce(snapshot->'probe'='true'::jsonb,false)) AS is_probe,
   coalesce(c.sequence_no,(snapshot#>>'{github,run}')::bigint,id) AS sequence_no,
   coalesce(c.attempt,(snapshot#>>'{github,attempt}')::int,1) AS attempt,
   coalesce(c.invalidated,false) AS invalidated
 FROM analyses a LEFT JOIN review_cards c ON c.analysis=a.id;
CREATE TABLE IF NOT EXISTS diagnostics (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 analysis bigint NOT NULL REFERENCES analyses(id),
 created timestamptz NOT NULL DEFAULT clock_timestamp(),
 requested_by text NOT NULL,
 test text NOT NULL,
 elapsed_ms double precision NOT NULL,
 outcome jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS diagnostic_history ON diagnostics(analysis,test);
CREATE TABLE IF NOT EXISTS review_targets (
 repo text NOT NULL,
 number bigint NOT NULL,
 head text NOT NULL,
 base text NOT NULL,
 active boolean NOT NULL,
 observed timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(repo,number)
);

-- Preserve the original review history, without granting older records the
-- assurance of a versioned seal. Never infer a new verdict for a legacy run.
DO $migration$
BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_trigger
                WHERE tgrelid='analyses'::regclass AND tgname='invalidate_review') THEN
  INSERT INTO review_cards(analysis,scope,sequence_no,attempt,created,details)
  SELECT id,scope,sequence_no,attempt,created,jsonb_build_object(
    'title', coalesce(snapshot#>>'{github,title}',snapshot#>>'{custom,title}','Retry settlement after timeout'),
    'head', snapshot->>'revision','critical','[]'::jsonb,'total',0,'passed',0,
    'status','Insufficient evidence','valid',false,'policy','Legacy',
    'issues',jsonb_build_array('Legacy snapshot · Recollect evidence under the current policy.')
  ) FROM review_runs WHERE NOT is_probe ON CONFLICT DO NOTHING;
 END IF;
END; $migration$;

-- Stored evidence is immutable. A correction requires a new run. Flag the
-- corresponding queue entry immediately if old data is edited or retired.
CREATE OR REPLACE FUNCTION invalidate_review_card() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
 IF TG_TABLE_NAME='analyses' THEN
  UPDATE review_cards SET invalidated=true WHERE analysis=OLD.id;
 ELSIF TG_OP='TRUNCATE' THEN
  UPDATE review_cards SET invalidated=true;
 ELSIF TG_OP='INSERT' THEN
  UPDATE review_cards SET invalidated=true WHERE analysis=NEW.analysis;
 ELSIF TG_OP='DELETE' THEN
  UPDATE review_cards SET invalidated=true WHERE analysis=OLD.analysis;
 ELSIF OLD IS DISTINCT FROM NEW THEN
  UPDATE review_cards SET invalidated=true WHERE analysis IN (OLD.analysis,NEW.analysis);
 END IF;
 RETURN NULL;
END; $$;
CREATE OR REPLACE TRIGGER invalidate_review
 AFTER UPDATE OF snapshot,project,delivery,expired ON analyses FOR EACH ROW
 WHEN ((OLD.snapshot,OLD.project,OLD.delivery,OLD.expired) IS DISTINCT FROM
       (NEW.snapshot,NEW.project,NEW.delivery,NEW.expired))
 EXECUTE FUNCTION invalidate_review_card();
CREATE OR REPLACE TRIGGER invalidate_evidence
 AFTER UPDATE OR DELETE OR INSERT ON artifacts FOR EACH ROW
 EXECUTE FUNCTION invalidate_review_card();
CREATE OR REPLACE TRIGGER invalidate_all_evidence
 AFTER TRUNCATE ON artifacts FOR EACH STATEMENT
 EXECUTE FUNCTION invalidate_review_card();

-- The evidence intake journal has its own revision counter for each review.
CREATE TABLE IF NOT EXISTS intake_events (
    ticket uuid NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    stamp timestamptz NOT NULL,
    body jsonb NOT NULL,
    PRIMARY KEY (ticket, position)
);
