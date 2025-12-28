# Ayrshare Social Comment Checker Agent

## GOAL
Monitor and track comments across all connected social media platforms. Store comments in database for engagement tracking, sentiment analysis, and response automation.

## API ENDPOINTS

### GET /comments/:id
Fetch comments for a specific post.

**Documentation**: [https://app.ayrshare.com/docs/apis/comments/overview](https://app.ayrshare.com/docs/apis/comments/overview)

```bash
curl -H "Authorization: Bearer YOUR_API_KEY" \
     -X GET https://api.ayrshare.com/api/comments/POST_ID
```

**Response:**
```json
{
  "status": "success",
  "facebook": {
    "comments": [
      {
        "comment": "Great post!",
        "commentId": "1234567890",
        "created": "2024-11-26T11:49:00Z",
        "from": {
          "id": "user_id",
          "username": "john_doe"
        },
        "likes": 5
      }
    ]
  }
}
```

### POST /comments/reply/:commentId
Reply to a specific comment.

```bash
curl -H "Authorization: Bearer YOUR_API_KEY" \
     -H 'Content-Type: application/json' \
     -d '{"platforms": ["facebook"], "comment": "Thanks!"}' \
     -X POST https://api.ayrshare.com/api/comments/reply/COMMENT_ID
```

### DELETE /comments/:id
Delete a comment.

```bash
curl -H "Authorization: Bearer YOUR_API_KEY" \
     -X DELETE https://api.ayrshare.com/api/comments/COMMENT_ID
```

---

## CONFIGURATION

### Environment Variables
```bash
AYRSHARE_API_KEY=your_api_key
AYRSHARE_PROFILE_KEY=your_profile_key  # Optional
DATABASE_URL=postgresql://...
```

### Supported Platforms
- Facebook
- Instagram
- LinkedIn
- TikTok
- Twitter/X
- YouTube

---

## DATABASE SCHEMA

### Table: social_comments
```sql
CREATE TABLE social_comments (
    id SERIAL PRIMARY KEY,
    
    -- Post info
    post_id TEXT NOT NULL,
    post_content TEXT,
    post_created TIMESTAMP,
    
    -- Comment info
    platform TEXT NOT NULL,
    comment_id TEXT NOT NULL,
    comment_text TEXT,
    
    -- Author info
    author_id TEXT,
    author_name TEXT,
    
    -- Engagement
    likes INTEGER DEFAULT 0,
    replies_count INTEGER DEFAULT 0,
    
    -- Status
    is_replied BOOLEAN DEFAULT FALSE,
    is_flagged BOOLEAN DEFAULT FALSE,
    sentiment TEXT,  -- positive, negative, neutral, question
    
    -- Timestamps
    comment_created_at TIMESTAMP,
    first_seen_at TIMESTAMP DEFAULT NOW(),
    last_updated_at TIMESTAMP DEFAULT NOW(),
    
    -- Raw data
    raw_data JSONB,
    
    UNIQUE(platform, comment_id)
);
```

---

## USAGE

### Local Script
```bash
# Fetch and display comments (no storage)
python3 implementation/ayrshare_comment_checker.py

# Fetch and store in database
python3 implementation/ayrshare_comment_checker.py --store

# Check more posts
python3 implementation/ayrshare_comment_checker.py --store --recent 100

# Show unreplied comments from database
python3 implementation/ayrshare_comment_checker.py --unreplied
```

### Modal Cron Job
```bash
# Deploy (runs every 15 minutes)
modal deploy modal_comment_checker.py

# Manual test run
modal run modal_comment_checker.py
```

---

## FEATURES

### 1. Comment Fetching
- Gets recent posts from history
- Fetches comments for each post
- Supports all connected platforms

### 2. Sentiment Analysis
Automatic sentiment detection:
- **❓ Question**: Contains ?, how, what, why, etc.
- **😊 Positive**: Contains love, great, thanks, ❤️, etc.
- **😟 Negative**: Contains hate, bad, scam, etc.
- **😐 Neutral**: Default

### 3. Database Storage
- Deduplication via UNIQUE constraint
- Tracks first_seen_at for new comments
- Updates engagement metrics (likes, replies)

### 4. Reply Tracking
- is_replied flag for workflow management
- Prioritizes questions and negative comments

---

## SCHEDULE

| Component | Schedule | Description |
|-----------|----------|-------------|
| Modal Cron | Every 15 min | Automated comment checking |
| Local Script | Manual | On-demand checking |

---

## RESPONSE WORKFLOW

### Priority Order
1. **Questions** - Potential leads, needs response
2. **Negative** - Reputation management
3. **Positive** - Thank and engage
4. **Neutral** - Optional engagement

### Marking as Replied
After responding via Ayrshare API:
```python
from ayrshare_comment_checker import mark_comment_replied
mark_comment_replied(comment_id, platform)
```

---

## EXAMPLE OUTPUT

```
🚀 Social Comment Checker - Modal Cron Job
============================================================
📅 2025-12-25 20:15:00
⏰ Schedule: Every 15 minutes

📜 Fetching recent posts...
✅ Found 30 recent posts
💬 Found 15 comments from 5 posts

💾 Storing comments in database...
   🆕 [instagram] john_doe: This is amazing! Where can I...
   🆕 [facebook] jane_smith: How do I get started?...

============================================================
✅ COMMENT CHECK COMPLETE
   🆕 New comments: 2
   🔄 Updated: 13

📊 LAST 24 HOURS:
   💬 Total: 25
   ❓ Questions: 5
   😟 Negative: 1
   📬 Unreplied: 8
```

---

## NEXT STEPS

1. [x] Create comment checker agent
2. [x] Create Modal cron job
3. [ ] Add AI-powered auto-reply suggestions
4. [ ] Add webhook for real-time comment notifications
5. [ ] Create dashboard for comment management

