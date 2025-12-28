# Instagram Post Likers Agent

## GOAL
Scrape all users who liked specific Instagram posts and convert them into leads for the DM agent.

## WORKFLOW

```
┌─────────────────────────────────────────────────────────────────┐
│  FORM SUBMISSION (via API)                                      │
│                                                                 │
│  User submits Instagram post URLs:                              │
│  - https://instagram.com/p/ABC123                              │
│  - https://instagram.com/p/XYZ789                              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  PHANTOMBUSTER LAUNCH                                           │
│                                                                 │
│  API Key: Kpx3EFwIgklnBZhLuAz6aZniGulllO7zbwKk3ESdML0          │
│  Agent ID: 6012275992389916 (Instagram Photo Likers)           │
│  → Scrapes up to 1000 likers per post                          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼ (~5-10 minutes)
┌─────────────────────────────────────────────────────────────────┐
│  RESULTS CHECK                                                  │
│                                                                 │
│  GET /results or --check-results                               │
│  → Fetches scraped profiles from PhantomBuster                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  PROCESS LEADS                                                  │
│                                                                 │
│  POST /process or --process-leads                              │
│  → Stores leads in instagram_leads table                       │
│  → Ready for DM agent                                          │
└─────────────────────────────────────────────────────────────────┘
```

---

## API ENDPOINTS

The API is deployed at Modal with these endpoints:

### POST /submit - Submit URLs for Scraping
```bash
curl -X POST https://stepbackyttv--instagram-likers-api-submit-urls.modal.run \
     -H "Content-Type: application/json" \
     -d '{
       "urls": [
         "https://www.instagram.com/p/ABC123/",
         "https://www.instagram.com/p/XYZ789/"
       ]
     }'
```

**Response:**
```json
{
  "status": "success",
  "submitted": 2,
  "launched": 2,
  "container_ids": ["abc123", "xyz789"],
  "message": "Submitted 2 posts for scraping. Results available in ~5-10 minutes."
}
```

### GET /status - Check Agent Status
```bash
curl https://stepbackyttv--instagram-likers-api-check-status.modal.run
```

### GET /results - Fetch Scraping Results
```bash
curl https://stepbackyttv--instagram-likers-api-get-results.modal.run
```

### POST /process - Process Results into Leads
```bash
curl -X POST https://stepbackyttv--instagram-likers-api-process-leads.modal.run \
     -H "Content-Type: application/json" \
     -d '{"campaign": "my_campaign"}'
```

---

## LOCAL CLI USAGE

```bash
# Submit post URLs for scraping
python3 implementation/instagram_post_likers_agent.py --submit "https://instagram.com/p/ABC123"

# Submit multiple URLs
python3 implementation/instagram_post_likers_agent.py --submit "url1" "url2" "url3"

# Check agent status
python3 implementation/instagram_post_likers_agent.py --check-status

# Check scraping results
python3 implementation/instagram_post_likers_agent.py --check-results

# Process leads into database
python3 implementation/instagram_post_likers_agent.py --process-leads

# With custom campaign name
python3 implementation/instagram_post_likers_agent.py --process-leads --campaign "viral_post_campaign"
```

---

## CONFIGURATION

### Environment Variables
```bash
# New PhantomBuster credentials for likers scraping
PHANTOMBUSTER_LIKERS_API_KEY=Kpx3EFwIgklnBZhLuAz6aZniGulllO7zbwKk3ESdML0
PHANTOMBUSTER_LIKERS_AGENT_ID=6012275992389916

# Database
DATABASE_URL=postgresql://...
```

---

## DATABASE TABLES

### instagram_liker_jobs
Tracks submitted scraping jobs.

```sql
CREATE TABLE instagram_liker_jobs (
    id SERIAL PRIMARY KEY,
    post_url TEXT NOT NULL,
    container_id TEXT,
    status TEXT DEFAULT 'pending',
    leads_count INTEGER DEFAULT 0,
    submitted_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### instagram_leads
Stores scraped leads (same table used by DM agent).

```sql
CREATE TABLE instagram_leads (
    id SERIAL PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    full_name TEXT,
    profile_url TEXT,
    ...
    campaign_name TEXT,
    contacted BOOLEAN DEFAULT FALSE,
    ...
);
```

---

## EXAMPLE WORKFLOW

### Step 1: Submit Post URLs
```bash
curl -X POST https://stepbackyttv--instagram-likers-api-submit-urls.modal.run \
     -H "Content-Type: application/json" \
     -d '{"urls": ["https://www.instagram.com/p/viral-post/"]}'
```

Output:
```json
{
  "status": "success",
  "submitted": 1,
  "launched": 1,
  "message": "Submitted 1 posts for scraping. Results available in ~5-10 minutes."
}
```

### Step 2: Wait ~5-10 Minutes

### Step 3: Check Results
```bash
curl https://stepbackyttv--instagram-likers-api-get-results.modal.run
```

Output:
```json
{
  "status": "success",
  "total_profiles": 847,
  "sample": [
    {"username": "user1", "fullName": "John Doe"},
    {"username": "user2", "fullName": "Jane Smith"}
  ]
}
```

### Step 4: Process Leads
```bash
curl -X POST https://stepbackyttv--instagram-likers-api-process-leads.modal.run \
     -d '{"campaign": "viral_post"}'
```

Output:
```json
{
  "status": "success",
  "profiles_found": 847,
  "new_leads": 632,
  "existing_leads": 215,
  "total_uncontacted": 1247
}
```

### Step 5: Run DM Agent
```bash
python3 implementation/instagram_dm_sales_agent.py
```

---

## DEPLOYED ENDPOINTS

| Endpoint | URL |
|----------|-----|
| Submit URLs | https://stepbackyttv--instagram-likers-api-submit-urls.modal.run |
| Check Status | https://stepbackyttv--instagram-likers-api-check-status.modal.run |
| Get Results | https://stepbackyttv--instagram-likers-api-get-results.modal.run |
| Process Leads | https://stepbackyttv--instagram-likers-api-process-leads.modal.run |

---

## INTEGRATION WITH FORMS

### HTML Form Example
```html
<form id="ig-scraper-form">
  <textarea name="urls" placeholder="Paste Instagram post URLs (one per line)"></textarea>
  <button type="submit">Scrape Likers</button>
</form>

<script>
document.getElementById('ig-scraper-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const urls = e.target.urls.value.split('\n').filter(u => u.trim());
  
  const response = await fetch('https://stepbackyttv--instagram-likers-api-submit-urls.modal.run', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({urls})
  });
  
  const result = await response.json();
  alert(`Submitted ${result.launched} posts for scraping!`);
});
</script>
```

---

## COMPLETE PIPELINE

```
1. Submit URLs via form/API
        ↓
2. PhantomBuster scrapes likers (~5-10 min)
        ↓
3. Process leads into database
        ↓
4. DM Agent sends personalized messages
        ↓
5. Track responses and conversions
```

