# Database Architecture

**Platform:** PostgreSQL (Neon DB)  
**Provider:** [Neon](https://neon.tech) - Serverless Postgres  
**Compatible with:** Supabase, any PostgreSQL provider  
**Last Updated:** December 2025

---

## Overview

The Agentic OS database contains **57 tables** organized into functional domains that power the autonomous agent workflows. The schema supports:

- Multi-platform social media management
- Lead generation and outreach automation
- Video content generation pipelines
- Analytics and performance tracking
- User authentication and session management

---

## Table Categories

### 🔧 Core Agent Infrastructure (3 tables)

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `agent_events` | Logs agent lifecycle events | `agent_id`, `event_type`, `event_data` (JSONB) |
| `agent_heartbeats` | Real-time agent health monitoring | `agent_id`, `status`, `cpu_percent`, `memory_percent`, `current_task` |
| `session` | Express session storage | `sid`, `sess` (JSON), `expire` |

### 👤 Users & Authentication (2 tables)

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `users` | User accounts with local/Google auth | `username`, `email`, `password`, `google_id`, `auth_method` |
| `platforms` | User platform connections status | `user_id`, `platform`, `connected`, `last_synced` |

---

## 📱 Social Media Management

### Social Profiles & Accounts (3 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `user_social_profiles` | Ayrshare-connected social accounts (Twitter, Instagram, Threads, etc.) | 8 |
| `social_media_accounts` | Platform account metadata | 0 |
| `analytics_accounts` | YouTube/social analytics tracking configs | 0 |

**Key Schema - `user_social_profiles`:**
```sql
- profile_key: Ayrshare profile key
- ref_id: Reference ID for API calls
- platform: "twitter", "instagram", "threads", etc.
- display_name, username, profile_url, user_image
- messaging_active: Boolean for DM features
- status: "active" / "inactive"
```

### Posts & Content (3 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `user_posts` | Master post records with Ayrshare integration | 4 |
| `platform_posts` | Per-platform post distribution records | 4 |
| `deleted_posts` | Tracking deleted Ayrshare posts | 6 |

### Comments & Messages (3 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `social_messages` | Inbox messages across platforms | 836 |
| `post_comments` | Comments on published posts | 0 |
| `social_comments` | Comment monitoring with sentiment | 0 |
| `archived_conversations` | Archived DM conversations | 0 |

---

## 📊 Analytics & Metrics

### Daily Platform Analytics (4 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `ayrshare_daily_analytics` | Comprehensive daily snapshots per platform | 54 |
| `daily_social_analytics` | User-specific daily platform metrics | 0 |
| `social_media_analytics` | Cross-platform aggregated stats | 6 |
| `analytics_data` | YouTube-specific historical data | 0 |

**Key Schema - `ayrshare_daily_analytics`:**
```sql
-- Audience
followers, following, subscribers_gained, subscribers_lost

-- Engagement  
likes, comments, shares, reposts, quotes, replies, reactions, dislikes

-- Views & Reach
views, reach, impressions, profile_views

-- Video (YouTube/TikTok)
video_count, video_views, watch_time_minutes, avg_view_duration_secs

-- CTA Clicks (TikTok)
bio_link_clicks, email_clicks, phone_clicks, address_clicks

-- Demographics (JSONB)
audience_ages, audience_countries, audience_genders, raw_data
```

### User Profile Analytics (1 table)

| Table | Purpose | Rows |
|-------|---------|------|
| `user_socialprofile_analytics` | Per-user platform analytics with audience demographics | 12 |

### Post-Level Stats (7 tables)

| Table | Platform | Key Metrics |
|-------|----------|-------------|
| `twitter_posts_stats` | Twitter/X | impressions, likes, retweets, replies, clicks |
| `instagram_posts_stats` | Instagram | impressions, reach, likes, comments, saves, shares |
| `facebook_posts_stats` | Facebook | impressions, likes, shares, comments, clicks |
| `linkedin_posts_stats` | LinkedIn | impressions, engagement, likes, comments, shares |
| `tiktok_posts_stats` | TikTok | views, likes, comments, shares, watch retention (JSONB) |
| `youtube_posts_stats` | YouTube | views, watch time, likes, comments, subscribers_gained |
| `reddit_posts_stats` | Reddit | score, upvote_ratio, comments, awards |

### Aggregated Views (1 table/view)

| Table | Purpose | Description |
|-------|---------|-------------|
| `v_social_growth` | Cross-platform growth tracking | Daily totals with growth percentages vs baseline |

---

## 📧 Email Marketing (Instantly.ai)

### Campaign Analytics (2 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `instantly_campaign_analytics_overview` | 24 campaign metrics including sales pipeline | 13 |
| `instantly_email_daily_analytics` | Per-account daily sent/bounced counts | 15 |

**Key Schema - `instantly_campaign_analytics_overview`:**
```sql
-- Opens
open_count, open_count_unique, open_count_unique_by_step

-- Clicks
link_click_count, link_click_count_unique, link_click_count_unique_by_step

-- Replies  
reply_count, reply_count_unique, reply_count_automatic

-- Deliverability
bounced_count, unsubscribed_count, emails_sent_count, contacted_count

-- Sales Pipeline
total_opportunities, total_opportunity_value, total_interested
total_meeting_booked, total_meeting_completed, total_closed
```

---

## 🎯 Lead Generation & Outreach

### Instagram Leads (3 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `instagram_leads` | Lead database with DM outreach tracking | 395 |
| `instagram_liker_jobs` | Apify scraper job tracking | 5 |
| `instagram_warm_lead_scraper` | Warm leads from engagement | 0 |

**Key Schema - `instagram_leads`:**
```sql
username, full_name, profile_url, instagram_id
source_photo_url  -- Where lead was found
contacted, contacted_at, message_sent
dm_success, dm_error
replied, replied_at, reply_content
status: "new" | "contacted" | "replied" | "converted"
campaign_name, template_used
```

### LinkedIn Automation (2 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `linkedin_agent_data` | PhantomBuster connection requests & results | 81 |
| `linkedin_connection_results` | Individual connection attempt records | 0 |

### Twitter Outreach (1 table)

| Table | Purpose | Rows |
|-------|---------|------|
| `twitter_outreach_agent` | Twitter DM outreach logs | 0 |

### Quora Marketing (1 table)

| Table | Purpose | Rows |
|-------|---------|------|
| `quora_answers` | Automated Quora answer posting | 0 |

### Reddit Marketing (2 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `reddit_posting_jobs` | Multi-subreddit posting jobs | 0 |
| `saved_subreddits` | User's saved target subreddits | 0 |

---

## 🎬 Video & Content Generation

### Video-to-Shorts Pipeline (1 table)

| Table | Purpose | Rows |
|-------|---------|------|
| `video_to_shorts_agent` | Klap.app video processing jobs & clips | 17 |

**Key Schema:**
```sql
id: TEXT (Klap ID)
status: "processing" | "complete" | "downloaded" | "failed"
src_url: Source video URL
folder_id: Klap project folder
virality_score: 0-100
virality_score_explanation: AI analysis text
publication_captions: JSONB platform-specific captions
output_video_url: Final download URL
```

### HeyGen Avatar Videos (2 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `heygen_videos` | AI avatar video generation | 0 |
| `gemini_video_agent` | Gemini+HeyGen video pipeline | 6 |

### YouTube Content Pipelines (4 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `youtube_long_form_heygen` | Long-form HeyGen recreations | 1 |
| `youtube_long_form_script` | AI-generated long-form scripts | 3 |
| `youtube_short_form_script` | Short-form script generation | 1 |
| `youtube_social_post` | Video-to-social-post conversion | 8 |

### AI Image/Video Generation (3 tables)

| Table | Purpose | Rows |
|-------|---------|------|
| `video_ugc_images` | FAL.ai image generation | 8 |
| `video_ugc_videos` | FAL.ai video generation | 45 |
| `wan_ai_influencer_results` | AI influencer video outputs | 4 |

### Custom Model Training (1 table)

| Table | Purpose | Rows |
|-------|---------|------|
| `custom_image_model_training` | Replicate LoRA model training jobs | 0 |

---

## 🔍 Competitor Research

### Scraped Competitor Content (4 tables)

| Table | Platform | Purpose |
|-------|----------|---------|
| `perplexity_youtube_competitor_agent` | YouTube | Competitor video analysis |
| `perplexity_tiktok_competitor_agent` | TikTok | Viral TikTok tracking |
| `perplexity_twitter_competitor_agent` | Twitter/X | Tweet analysis |
| `tiktok_competitor_data` | TikTok | Raw scraped TikTok data |
| `twitter_competitor_agent` | Twitter/X | Tweet engagement tracking |

---

## 💰 E-commerce (1 table)

| Table | Purpose | Rows |
|-------|---------|------|
| `ecommerce_analytics` | Order tracking and revenue | 0 |

---

## Entity Relationship Diagram (Simplified)

```
┌─────────────┐       ┌──────────────────────┐
│   users     │──────<│  user_social_profiles │
└─────────────┘       └──────────────────────┘
      │                         │
      │                         │
      ▼                         ▼
┌─────────────┐       ┌──────────────────────┐
│ user_posts  │──────<│    platform_posts    │
└─────────────┘       └──────────────────────┘
                               │
                               ▼
                      ┌──────────────────────┐
                      │ [platform]_posts_stats│
                      └──────────────────────┘

┌─────────────────────┐      ┌─────────────────────┐
│   instagram_leads   │      │  linkedin_agent_data │
└─────────────────────┘      └─────────────────────┘
          │                            │
          ▼                            ▼
    DM Outreach                LinkedIn Automation

┌─────────────────────┐      ┌─────────────────────┐
│video_to_shorts_agent│──────│    Klap.app API     │
└─────────────────────┘      └─────────────────────┘
```

---

## Data Types Reference

| Type | Usage |
|------|-------|
| `SERIAL` / `INTEGER` | Auto-incrementing IDs |
| `TEXT` | Strings (URLs, names, content) |
| `JSONB` | Flexible nested data (raw_data, demographics, etc.) |
| `BOOLEAN` | Flags (is_verified, contacted, dm_success) |
| `TIMESTAMP` | Event times (created_at, updated_at, completed_at) |
| `DATE` | Daily aggregations (analytics dates) |
| `NUMERIC` / `REAL` | Percentages, scores, rates |
| `UUID` | Unique identifiers (instagram_leads.id) |
| `ARRAY` | Lists (tags, hashtags, mentions) |

---

## Connection Details

```
Provider: Neon (Serverless PostgreSQL)
SSL Mode: require
Connection Pooling: PgBouncer enabled

Environment Variable:
DATABASE_URL=postgresql://neondb_owner:***@ep-sparkling-hall-af9b80si.c-2.us-west-2.aws.neon.tech/neondb?sslmode=require
```

---

## Migration Files

Located in `/migrations/`:
- `001_create_instagram_leads.sql` - Instagram leads table
- `002_create_quora_answers.sql` - Quora answers table

---

## Key Indexes

The database includes the following important indexes:
- `idx_ayrshare_date` - Fast date lookups on analytics
- `idx_ayrshare_platform` - Platform filtering
- Unique constraints on `(date, platform)` for upsert operations

---

## Notes for Developers

1. **JSONB Columns**: Many tables use `raw_data JSONB` to store complete API responses for debugging
2. **Upsert Pattern**: Analytics tables use `ON CONFLICT DO UPDATE` for idempotent daily updates
3. **Status Fields**: Most workflow tables use status enums: `pending → processing → complete/failed`
4. **Timestamps**: All tables include `created_at`, most include `updated_at`
5. **User Isolation**: Most tables reference `user_id` for multi-tenancy (current: user_id=2)



