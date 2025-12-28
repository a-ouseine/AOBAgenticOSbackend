"""
Modal Cron Job: Social Comment Responder

AI-powered auto-responder that uses Claude to generate contextual replies
to social media comments every 15 minutes.

Features:
- Prioritizes questions and negative comments
- Uses Claude 3.5 Sonnet for intelligent responses
- Brand voice consistency
- Automatic reply posting via Ayrshare API
- Rate-limited to avoid spam

Schedule: Every 15 minutes

Deploy: modal deploy modal_comment_responder.py
Test:   modal run modal_comment_responder.py
"""

import modal
import json

app = modal.App("social-comment-responder")

image = modal.Image.debian_slim(python_version="3.11").pip_install(
    "requests",
    "psycopg2-binary",
)

# Brand configuration
BRAND_CONFIG = {
    'name': 'Kevin',
    'tone': 'friendly, helpful, professional',
    'topics': 'AI, automation, no-code tools, entrepreneurship',
    'style': 'Keep responses concise (1-2 sentences max). Use emojis sparingly. Be authentic and conversational.',
    'cta': 'For questions about services, encourage DMs or mention relevant resources.',
}

# Max replies per run to avoid rate limits and spam
MAX_REPLIES_PER_RUN = 5


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("agenticos-secrets")],
    schedule=modal.Cron("*/15 * * * *"),  # Every 15 minutes
    timeout=300,
)
def run_comment_responder():
    """Fetch unreplied comments, generate AI responses, and post replies"""
    import os
    import requests
    import psycopg2
    from datetime import datetime

    print("🤖 Social Comment Responder - Modal Cron Job")
    print("=" * 60)
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"⏰ Schedule: Every 15 minutes")
    print(f"🎯 Max replies per run: {MAX_REPLIES_PER_RUN}")

    # Get secrets
    ayrshare_api_key = os.environ['AYRSHARE_API_KEY']
    ayrshare_profile_key = os.environ.get('AYRSHARE_PROFILE_KEY', '')
    anthropic_api_key = os.environ['ANTHROPIC_API_KEY']
    database_url = os.environ['DATABASE_URL']

    ayrshare_headers = {
        'Authorization': f'Bearer {ayrshare_api_key}',
        'Content-Type': 'application/json'
    }
    if ayrshare_profile_key:
        ayrshare_headers['Profile-Key'] = ayrshare_profile_key

    # Step 1: Get unreplied comments from database
    print("\n📬 Fetching unreplied comments...")
    
    conn = psycopg2.connect(database_url)
    cursor = conn.cursor()

    # Ensure table exists (in case comment checker hasn't run yet)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS social_comments (
            id SERIAL PRIMARY KEY,
            post_id TEXT NOT NULL,
            post_content TEXT,
            post_created TIMESTAMP,
            platform TEXT NOT NULL,
            comment_id TEXT NOT NULL,
            comment_text TEXT,
            author_id TEXT,
            author_name TEXT,
            likes INTEGER DEFAULT 0,
            replies_count INTEGER DEFAULT 0,
            is_replied BOOLEAN DEFAULT FALSE,
            is_flagged BOOLEAN DEFAULT FALSE,
            sentiment TEXT,
            comment_created_at TIMESTAMP,
            first_seen_at TIMESTAMP DEFAULT NOW(),
            last_updated_at TIMESTAMP DEFAULT NOW(),
            raw_data JSONB,
            UNIQUE(platform, comment_id)
        )
    ''')
    conn.commit()

    # Get unreplied comments, prioritized
    cursor.execute('''
        SELECT id, platform, comment_id, comment_text, author_name, 
               sentiment, post_content, post_id
        FROM social_comments
        WHERE is_replied = FALSE
          AND comment_text IS NOT NULL
          AND LENGTH(comment_text) > 2
        ORDER BY 
            CASE 
                WHEN sentiment = 'question' THEN 0 
                WHEN sentiment = 'negative' THEN 1
                WHEN sentiment = 'positive' THEN 2
                ELSE 3 
            END,
            first_seen_at ASC
        LIMIT %s
    ''', (MAX_REPLIES_PER_RUN,))

    comments = cursor.fetchall()
    
    if not comments:
        print("✅ No unreplied comments found!")
        cursor.close()
        conn.close()
        return {"status": "success", "processed": 0, "replied": 0}

    print(f"📝 Found {len(comments)} comments to respond to")

    # Platform-specific guidelines
    platform_guidelines = {
        'twitter': 'Keep under 280 characters. Be punchy.',
        'instagram': 'Can use more emojis. Keep friendly and visual.',
        'facebook': 'Can be slightly longer. Professional but warm.',
        'linkedin': 'More professional tone. Avoid emojis.',
        'tiktok': 'Casual, trendy language. Emojis welcome.',
        'youtube': 'Can be more detailed. Thank viewers.'
    }

    def generate_reply(comment_text, post_content, platform):
        """Generate reply using Claude"""
        platform_guide = platform_guidelines.get(platform, 'Keep it friendly and concise.')
        
        prompt = f"""You are a social media manager responding to comments as {BRAND_CONFIG['name']}.

BRAND VOICE:
- Tone: {BRAND_CONFIG['tone']}
- Topics: {BRAND_CONFIG['topics']}
- Style: {BRAND_CONFIG['style']}
- CTA: {BRAND_CONFIG['cta']}

PLATFORM: {platform.upper()}
Platform guidelines: {platform_guide}

ORIGINAL POST:
{post_content[:500] if post_content else 'No post content available'}

COMMENT TO REPLY TO:
"{comment_text}"

Generate a single, natural reply. Do NOT include any prefixes like "Reply:" or quotation marks.
Just output the reply text directly, ready to post."""

        try:
            response = requests.post(
                'https://api.anthropic.com/v1/messages',
                headers={
                    'x-api-key': anthropic_api_key,
                    'anthropic-version': '2023-06-01',
                    'content-type': 'application/json'
                },
                json={
                    'model': 'claude-sonnet-4-20250514',
                    'max_tokens': 150,
                    'messages': [{'role': 'user', 'content': prompt}]
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                reply = data['content'][0]['text'].strip()
                reply = reply.replace('Reply:', '').replace('"', '').strip()
                return reply
            else:
                print(f"   ⚠️ Claude API error: {response.status_code}")
                return None
        except Exception as e:
            print(f"   ⚠️ Claude request failed: {e}")
            return None

    def post_reply(comment_id, platform, reply_text):
        """Post reply via Ayrshare"""
        try:
            response = requests.post(
                f'https://api.ayrshare.com/api/comments/reply/{comment_id}',
                headers=ayrshare_headers,
                json={'platforms': [platform], 'comment': reply_text}
            )
            return response.status_code == 200
        except:
            return False

    # Process comments
    processed = 0
    replied = 0
    errors = 0

    for comment in comments:
        db_id, platform, comment_id, comment_text, author_name, sentiment, post_content, post_id = comment
        
        sentiment_emoji = {'question': '❓', 'negative': '😟', 'positive': '😊', 'neutral': '😐'}.get(sentiment, '💬')
        author = author_name or 'Unknown'
        
        print(f"\n{'─' * 50}")
        print(f"   {sentiment_emoji} [{platform.upper()}] @{author}")
        print(f"   💬 \"{comment_text[:80]}{'...' if len(comment_text or '') > 80 else ''}\"")
        
        # Generate reply
        reply = generate_reply(comment_text, post_content, platform)
        
        if not reply:
            errors += 1
            continue
        
        print(f"   🤖 \"{reply}\"")
        processed += 1
        
        # Post reply
        success = post_reply(comment_id, platform, reply)
        
        if success:
            print(f"   ✅ Posted!")
            # Mark as replied
            cursor.execute('''
                UPDATE social_comments 
                SET is_replied = TRUE, last_updated_at = NOW()
                WHERE id = %s
            ''', (db_id,))
            conn.commit()
            replied += 1
        else:
            print(f"   ❌ Failed to post")
            errors += 1

    cursor.close()
    conn.close()

    # Summary
    print(f"\n{'=' * 60}")
    print(f"✅ RESPONDER COMPLETE")
    print(f"   📝 Processed: {processed}")
    print(f"   ✅ Replied: {replied}")
    print(f"   ❌ Errors: {errors}")

    return {
        "status": "success",
        "processed": processed,
        "replied": replied,
        "errors": errors
    }


@app.local_entrypoint()
def main():
    result = run_comment_responder.remote()
    print(f"\n🎉 Complete! Result: {result}")

