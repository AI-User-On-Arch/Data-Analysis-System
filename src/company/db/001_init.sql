-- Initial schema for the Data Analysis System (applied idempotently at startup).

CREATE TABLE IF NOT EXISTS datasets (
    id text PRIMARY KEY,
    name text NOT NULL,
    created_at timestamptz NOT NULL,
    source text,
    raw_rows jsonb,
    clean_rows jsonb,
    columns jsonb,
    profile jsonb,
    cleaning_log jsonb,
    analysis jsonb,
    chart_specs jsonb,
    charts jsonb
);

CREATE TABLE IF NOT EXISTS conversations (
    id text PRIMARY KEY,
    dataset_id text REFERENCES datasets(id) ON DELETE CASCADE,
    question_limit int NOT NULL,
    question_count int NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS questions (
    id bigserial PRIMARY KEY,
    conversation_id text REFERENCES conversations(id) ON DELETE CASCADE,
    dataset_id text,
    question text,
    answer text,
    sources jsonb,
    grounded bool,
    is_default bool,
    created_at timestamptz NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_conversations_dataset_id
    ON conversations (dataset_id);

CREATE INDEX IF NOT EXISTS idx_questions_conversation_id
    ON questions (conversation_id);
