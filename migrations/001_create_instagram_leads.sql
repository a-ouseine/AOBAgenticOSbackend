-- Instagram Leads Table
-- Stores all lead data from Instagram scrapes with DM tracking
-- Database: Neon (PostgreSQL)

CREATE TABLE IF NOT EXISTS instagram_leads (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Core Instagram Data
    username TEXT NOT NULL,
    full_name TEXT,
    profile_url TEXT,
    profile_picture_url TEXT,
    instagram_id TEXT,
    is_verified BOOLEAN DEFAULT FALSE,
    
    -- Source tracking
    source_photo_url TEXT,
    scraped_at TIMESTAMPTZ,
    
    -- DM Outreach tracking
    contacted BOOLEAN DEFAULT FALSE,
    contacted_at TIMESTAMPTZ,
    message_sent TEXT,
    dm_success BOOLEAN,
    dm_error TEXT,
    
    -- Response tracking
    replied BOOLEAN DEFAULT FALSE,
    replied_at TIMESTAMPTZ,
    reply_content TEXT,
    
    -- Lead status
    status TEXT DEFAULT 'new' CHECK (status IN ('new', 'contacted', 'replied', 'qualified', 'converted', 'unsubscribed')),
    
    -- Campaign tracking
    campaign_name TEXT,
    template_used TEXT,
    
    -- Metadata
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    -- Prevent duplicate leads
    CONSTRAINT unique_instagram_username UNIQUE (username)
);

-- Indexes for fast lookups
CREATE INDEX IF NOT EXISTS idx_instagram_leads_username ON instagram_leads(username);
CREATE INDEX IF NOT EXISTS idx_instagram_leads_contacted ON instagram_leads(contacted);
CREATE INDEX IF NOT EXISTS idx_instagram_leads_status ON instagram_leads(status);
CREATE INDEX IF NOT EXISTS idx_instagram_leads_campaign ON instagram_leads(campaign_name);

-- Auto-update updated_at timestamp
CREATE OR REPLACE FUNCTION update_instagram_leads_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_instagram_leads_updated_at ON instagram_leads;
CREATE TRIGGER trigger_instagram_leads_updated_at
    BEFORE UPDATE ON instagram_leads
    FOR EACH ROW
    EXECUTE FUNCTION update_instagram_leads_updated_at();

