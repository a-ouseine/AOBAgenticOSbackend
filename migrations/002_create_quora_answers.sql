-- Migration: 002_create_quora_answers
-- Description: Create table for tracking Quora answer submissions
-- Date: 2024-12-18

CREATE TABLE IF NOT EXISTS quora_answers (
    id SERIAL PRIMARY KEY,
    
    -- Question info
    question_url TEXT UNIQUE NOT NULL,
    question_text TEXT,
    topic TEXT,
    
    -- Answer info
    answer_text TEXT,
    answer_preview TEXT GENERATED ALWAYS AS (LEFT(answer_text, 200)) STORED,
    
    -- Status
    success BOOLEAN DEFAULT FALSE,
    error TEXT,
    
    -- Timestamps
    found_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    posted_at TIMESTAMP WITH TIME ZONE,
    
    -- Metadata
    brand_mentioned BOOLEAN DEFAULT FALSE,
    upvotes INTEGER DEFAULT 0,
    views INTEGER DEFAULT 0,
    
    -- Tracking
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Index for quick lookups
CREATE INDEX IF NOT EXISTS idx_quora_answers_url ON quora_answers(question_url);
CREATE INDEX IF NOT EXISTS idx_quora_answers_topic ON quora_answers(topic);
CREATE INDEX IF NOT EXISTS idx_quora_answers_success ON quora_answers(success);
CREATE INDEX IF NOT EXISTS idx_quora_answers_posted ON quora_answers(posted_at);

-- Update trigger
CREATE OR REPLACE FUNCTION update_quora_answers_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS quora_answers_updated ON quora_answers;
CREATE TRIGGER quora_answers_updated
    BEFORE UPDATE ON quora_answers
    FOR EACH ROW
    EXECUTE FUNCTION update_quora_answers_timestamp();

