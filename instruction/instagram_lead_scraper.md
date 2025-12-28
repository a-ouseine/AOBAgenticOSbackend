# Instagram Lead Scraper - End-to-End Workflow

## GOAL
Automated pipeline to scrape Instagram post likers as leads for the DM sales agent.

## WORKFLOW OVERVIEW

```
┌─────────────────────────────────────────────────────────────────┐
│  DAILY CRON (10 AM UTC)                                         │
│                                                                 │
│  1. Check PhantomBuster for new liker results                  │
│  2. Store new leads in instagram_leads table                   │
│  3. Ready for DM agent to process                              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  MANUAL TRIGGER (or schedule separately)                        │
│                                                                 │
│  1. Use Playwright to check target accounts for new posts      │
│  2. Store new post URLs in instagram_monitored_posts           │
│  3. Launch PhantomBuster to scrape post likers                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  DM AGENT (separate process)                                    │
│                                                                 │
│  1. Read uncontacted leads from instagram_leads                │
│  2. Send personalized DMs via Playwright                       │
│  3. Mark as contacted                                          │
└─────────────────────────────────────────────────────────────────┘
```

---

## PHANTOMBUSTER CONFIGURATION

### Instagram Post Likers Phantom
- **Phantom ID**: `6012275992389916`
- **Purpose**: Scrapes users who liked a specific Instagram post
- **Output**: JSON with username, fullName, profileUrl, etc.

### API Endpoints Used
```bash
# Launch phantom with a post URL
POST https://api.phantombuster.com/api/v2/agents/launch
{
  "id": "6012275992389916",
  "argument": {
    "spreadsheetUrl": "https://www.instagram.com/p/ABC123/",
    "numberOfLikersPerPost": 1000
  }
}

# Fetch results
GET https://api.phantombuster.com/api/v2/agents/fetch-output?id=6012275992389916
```

---

## DATABASE TABLES

### instagram_monitored_posts
Tracks posts that have been sent to PhantomBuster.

```sql
CREATE TABLE instagram_monitored_posts (
    id SERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    post_url TEXT NOT NULL UNIQUE,
    shortcode TEXT,
    phantom_sent BOOLEAN DEFAULT FALSE,
    phantom_sent_at TIMESTAMP,
    leads_fetched BOOLEAN DEFAULT FALSE,
    leads_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### instagram_leads
Stores scraped leads for the DM agent.

```sql
CREATE TABLE instagram_leads (
    id SERIAL PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    full_name TEXT,
    profile_url TEXT,
    profile_picture_url TEXT,
    instagram_id TEXT,
    is_verified BOOLEAN DEFAULT FALSE,
    source_photo_url TEXT,
    scraped_at TIMESTAMP,
    campaign_name TEXT,
    template_used TEXT,
    message_sent TEXT,
    contacted BOOLEAN DEFAULT FALSE,
    contacted_at TIMESTAMP,
    response_received BOOLEAN DEFAULT FALSE,
    response_text TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

---

## USAGE

### Local Script

```bash
# Monitor accounts for new posts and send to PhantomBuster
python3 implementation/instagram_lead_scraper.py --monitor @kevbuildsapps

# Check PhantomBuster for new leads
python3 implementation/instagram_lead_scraper.py --check-results

# Show uncontacted leads
python3 implementation/instagram_lead_scraper.py --process-leads

# Full workflow
python3 implementation/instagram_lead_scraper.py --full-workflow @kevbuildsapps
```

### Modal Cron Job

```bash
# Deploy (daily at 10 AM UTC)
modal deploy modal_instagram_lead_scraper.py

# Manual test run
modal run modal_instagram_lead_scraper.py
```

---

## DEPLOYED MODAL APPS

| App | Schedule | Purpose |
|-----|----------|---------|
| `instagram-lead-scraper` | Daily 10 AM UTC | Check PhantomBuster for new leads |
| `social-comment-manager` | Every 15 min | Comment checker + responder |
| `instantly-analytics` | 11 PM UTC | Email analytics |
| `ayrshare-daily-analytics` | 11 PM UTC | Social media analytics |
| `instantly-campaign-analytics` | 11 PM UTC | Campaign analytics |

---

## ENVIRONMENT VARIABLES

```bash
PHANTOMBUSTER_API_KEY=xxx
INSTAGRAM_LIKER_PHANTOM_ID=6012275992389916  # Optional, defaults to this
DATABASE_URL=postgresql://...
```

---

## TARGET ACCOUNTS

Configure in `modal_instagram_lead_scraper.py`:

```python
TARGET_ACCOUNTS = ["kevbuildsapps"]  # Accounts to monitor
```

---

## COMPLETE DM AGENT PIPELINE

### Step 1: Scrape Leads
```bash
# Option A: Run locally
python3 implementation/instagram_lead_scraper.py --monitor @targetaccount

# Option B: Modal cron runs daily
```

### Step 2: Process Leads (happens automatically)
Leads are stored in `instagram_leads` with `contacted = FALSE`

### Step 3: Run DM Agent
```bash
python3 implementation/instagram_dm_sales_agent.py
```

### Step 4: Monitor Results
```bash
# Check uncontacted leads count
python3 implementation/instagram_lead_scraper.py --process-leads
```

---

## EXAMPLE OUTPUT

```
🔍 Instagram Lead Scraper - PhantomBuster Result Checker
============================================================
📅 2025-12-26 10:00:00
⏰ Schedule: Daily at 10 AM UTC
🔑 Phantom ID: 6012275992389916

📥 Fetching results from PhantomBuster...
📄 Fetching: https://phantombuster.s3.amazonaws.com/.../result.json
✅ Retrieved 847 liker profiles

💾 Storing leads...
   🆕 @user1
   🆕 @user2
   🆕 @user3
   ... (continuing)

============================================================
✅ RESULT CHECKER COMPLETE
   🆕 New leads: 523
   📋 Already existed: 324
   📬 Total uncontacted: 1,247
```

---

## TROUBLESHOOTING

### PhantomBuster not returning results
1. Check phantom is configured correctly in PhantomBuster dashboard
2. Verify Instagram session cookie is valid
3. Check API key permissions

### No posts found
1. Verify target account is public
2. Check Playwright is installed: `playwright install chromium`
3. Account might have no recent posts

### Leads not being stored
1. Check DATABASE_URL is set
2. Verify table exists with correct schema
3. Check for duplicate username conflicts

---

## NEXT STEPS

1. [x] Create post monitor with Playwright
2. [x] Create PhantomBuster launcher
3. [x] Create daily result checker
4. [x] Deploy Modal cron job
5. [ ] Add multiple account monitoring
6. [ ] Add lead quality scoring
7. [ ] Add automatic DM agent triggering

