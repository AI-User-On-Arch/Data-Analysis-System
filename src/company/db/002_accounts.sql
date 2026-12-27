-- Slice 3: named accounts. Existing rows backfill to the default account user1.

ALTER TABLE datasets
    ADD COLUMN IF NOT EXISTS account_id text NOT NULL DEFAULT 'user1';

ALTER TABLE conversations
    ADD COLUMN IF NOT EXISTS account_id text NOT NULL DEFAULT 'user1';

ALTER TABLE questions
    ADD COLUMN IF NOT EXISTS account_id text NOT NULL DEFAULT 'user1';

CREATE INDEX IF NOT EXISTS idx_datasets_account_id
    ON datasets (account_id);
