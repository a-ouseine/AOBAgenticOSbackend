# Ayrshare Social Comment Responder Agent

## GOAL
AI-powered auto-responder that uses Claude to generate contextual, brand-appropriate replies to social media comments.

## FEATURES

### 1. AI-Powered Responses
- Uses Claude 3.5 Sonnet for intelligent reply generation
- Context-aware: considers original post content
- Platform-specific tone adjustments

### 2. Priority Handling
Comments are prioritized in this order:
1. ❓ **Questions** - Highest priority (potential leads)
2. 😟 **Negative** - Reputation management
3. 😊 **Positive** - Engagement building
4. 😐 **Neutral** - Optional

### 3. Brand Voice
Configured brand personality:
```python
BRAND_CONFIG = {
    'name': 'Kevin',
    'tone': 'friendly, helpful, professional',
    'topics': 'AI, automation, no-code tools, entrepreneurship',
    'style': 'Keep responses concise (1-2 sentences max). Use emojis sparingly.',
    'cta': 'For questions about services, encourage DMs.',
}
```

### 4. Platform Optimization
- **Twitter/X**: Under 280 chars, punchy
- **Instagram**: More emojis, friendly
- **LinkedIn**: Professional, no emojis
- **TikTok**: Casual, trendy
- **YouTube**: More detailed, thank viewers
- **Facebook**: Professional but warm

---

## API ENDPOINTS

### POST /comments/reply/:commentId
Reply to a specific comment.

```bash
curl -H "Authorization: Bearer YOUR_API_KEY" \
     -H 'Content-Type: application/json' \
     -d '{"platforms": ["facebook"], "comment": "Thanks for your feedback!"}' \
     -X POST https://api.ayrshare.com/api/comments/reply/COMMENT_ID
```

**Response:**
```json
{
  "status": "success",
  "facebook": {
    "status": "success",
    "commentId": "0987654321",
    "comment": "Thanks for your feedback!",
    "platform": "facebook"
  }
}
```

---

## CONFIGURATION

### Environment Variables
```bash
AYRSHARE_API_KEY=your_api_key
AYRSHARE_PROFILE_KEY=your_profile_key  # Optional
ANTHROPIC_API_KEY=sk-ant-xxx           # Required for AI
DATABASE_URL=postgresql://...
```

### Rate Limiting
- **MAX_REPLIES_PER_RUN**: 5 (prevents spam)
- **Schedule**: Every 15 minutes
- **Max per hour**: ~20 replies

---

## USAGE

### Local Script
```bash
# Preview replies (no posting)
python3 implementation/ayrshare_comment_responder.py

# Preview with dry run
python3 implementation/ayrshare_comment_responder.py --dry-run

# Auto-reply mode (posts to social media)
python3 implementation/ayrshare_comment_responder.py --auto-reply

# Limit processing
python3 implementation/ayrshare_comment_responder.py --auto-reply --limit 5

# Filter by priority
python3 implementation/ayrshare_comment_responder.py --priority questions
```

### Modal Cron Job (Combined)
The comment checker and responder are combined into one job:

```bash
# Deploy (runs every 15 minutes)
modal deploy modal_social_comments.py

# Manual test
modal run modal_social_comments.py
```

---

## WORKFLOW

```
Every 15 minutes:
┌─────────────────────────────────────┐
│  PHASE 1: Fetch Comments            │
│  - Get post history from Ayrshare   │
│  - Fetch comments for each post     │
│  - Store new comments in database   │
│  - Detect sentiment (Q/+/-/neutral) │
└─────────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────┐
│  PHASE 2: Generate & Post Replies   │
│  - Get unreplied comments (max 5)   │
│  - Prioritize questions & negative  │
│  - Generate reply via Claude        │
│  - Post reply via Ayrshare          │
│  - Mark as replied in database      │
└─────────────────────────────────────┘
```

---

## DEPLOYED MODAL APPS

| App | Schedule | Purpose |
|-----|----------|---------|
| `social-comment-manager` | */15 min | Combined checker + responder |
| `ayrshare-daily-analytics` | 11 PM UTC | Daily social analytics |
| `instantly-analytics` | 11 PM UTC | Email account analytics |
| `instantly-campaign-analytics` | 11 PM UTC | Campaign overview |
| `database-manager` | Variable | Database maintenance |

---

## EXAMPLE OUTPUT

```
🤖 Social Comment Manager - Modal Cron Job
============================================================
📅 2025-12-25 20:48:19
⏰ Schedule: Every 15 minutes

📬 PHASE 1: Fetching Comments
────────────────────────────────────────
📜 Found 25 recent posts
💬 Found 12 total comments
   🆕 [instagram] @sarah_fitness: How do I get started with...
   🆕 [tiktok] @ai_curious: This is amazing! 🔥...
✅ Stored: 2 new, 10 updated

🤖 PHASE 2: Generating Replies
────────────────────────────────────────
📝 2 comments to respond to

   ❓ [INSTAGRAM] @sarah_fitness
   💬 "How do I get started with AI automation?"
   🤖 "Great question! DM me and I'll share some resources to get you started 🚀"
   ✅ Posted!

   😊 [TIKTOK] @ai_curious
   💬 "This is amazing! 🔥"
   🤖 "Thanks so much! More content coming soon 🙌"
   ✅ Posted!

============================================================
✅ SOCIAL COMMENT MANAGER COMPLETE
   📬 New comments: 2
   🔄 Updated: 10
   💬 Replies sent: 2
   ❌ Errors: 0
```

---

## CUSTOMIZATION

### Modify Brand Voice
Edit `BRAND_CONFIG` in:
- `implementation/ayrshare_comment_responder.py`
- `modal_social_comments.py`

### Adjust Reply Limits
Change `MAX_REPLIES_PER_RUN` (default: 5)

### Change Schedule
Modify cron expression in `modal_social_comments.py`:
```python
schedule=modal.Cron("*/15 * * * *")  # Every 15 minutes
schedule=modal.Cron("*/30 * * * *")  # Every 30 minutes
schedule=modal.Cron("0 * * * *")      # Every hour
```

---

## SAFETY FEATURES

1. **Rate Limiting**: Max 5 replies per run
2. **Deduplication**: Won't reply to same comment twice
3. **Sentiment Priority**: Questions/negative first
4. **Database Tracking**: Full audit trail
5. **Error Handling**: Continues on individual failures

---

## NEXT STEPS

1. [x] Create comment checker agent
2. [x] Create comment responder agent
3. [x] Combine into single Modal job
4. [x] Deploy with 15-minute schedule
5. [ ] Add custom response templates for FAQs
6. [ ] Add flagging for human review
7. [ ] Add reply quality scoring

