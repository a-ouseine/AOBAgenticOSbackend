"""
Modal Cron Job: Social Comment Manager (Checker + Responder)

Combined agent that:
1. Fetches comments from all social platforms
2. Stores new comments in database with sentiment analysis
3. Generates AI-powered replies using Claude
4. Posts replies automatically

Schedule: Every 15 minutes

Deploy: modal deploy modal_social_comments.py
Test:   modal run modal_social_comments.py
"""

import modal
import json

app = modal.App("social-comment-manager")

image = modal.Image.debian_slim(python_version="3.11").pip_install(
    "requests",
    "psycopg2-binary",
)

PLATFORMS = ['facebook', 'instagram', 'linkedin', 'tiktok', 'twitter', 'youtube']

# Brand configuration
BRAND_CONFIG = {
    'name': 'Kevin',
    'tone': 'friendly, helpful, professional, hyped',
    'topics': 'AI, automation, no-code tools, entrepreneurship, Creator OS, No Code Academy',
    'style': 'Keep responses concise (1-2 sentences max). Use emojis sparingly. Be authentic and conversational.',
    'cta': 'Always naturally mention that Creator OS is taking off and/or the No Code Academy is sick. Weave these into your response authentically - don\'t force it if it doesn\'t fit.',
    'products': 'Creator OS (our AI operating system for creators), No Code Academy (our training program)',
}

# Settings
MAX_REPLIES_PER_RUN = 5


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("agenticos-secrets")],
    schedule=modal.Cron("*/15 * * * *"),  # Every 15 minutes
    timeout=600,  # 10 minutes
)
def run_social_comment_manager():
    """
    Combined workflow:
    1. Fetch new comments from Ayrshare
    2. Store in database with sentiment
    3. Generate and post AI replies to priority comments
    """
    import os
    import requests
    import psycopg2
    from datetime import datetime

    print("🤖 Social Comment Manager - Modal Cron Job")
    print("=" * 60)
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("⏰ Schedule: Every 15 minutes")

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

    # Connect to database
    conn = psycopg2.connect(database_url)
    cursor = conn.cursor()

    # Ensure table exists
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
        );
        CREATE INDEX IF NOT EXISTS idx_comments_platform ON social_comments(platform);
        CREATE INDEX IF NOT EXISTS idx_comments_post_id ON social_comments(post_id);
        CREATE INDEX IF NOT EXISTS idx_comments_first_seen ON social_comments(first_seen_at);
    ''')
    conn.commit()

    # ========================================
    # PHASE 1: FETCH & STORE COMMENTS
    # ========================================
    print("\n📬 PHASE 1: Fetching Comments")
    print("─" * 40)

    # Get post history
    history_response = requests.get(
        'https://api.ayrshare.com/api/history',
        headers=ayrshare_headers,
        params={'limit': 30, 'status': 'success'}
    )

    posts = []
    if history_response.status_code == 200:
        posts = history_response.json()
        if isinstance(posts, dict):
            posts = posts.get('posts', [])
    
    print(f"📜 Found {len(posts)} recent posts")

    # Fetch comments for each post
    all_comments = []
    
    for post in posts:
        post_id = post.get('id') or post.get('_id')
        if not post_id:
            continue

        comments_response = requests.get(
            f'https://api.ayrshare.com/api/comments/{post_id}',
            headers=ayrshare_headers
        )

        if comments_response.status_code == 200:
            comments_data = comments_response.json()
            
            if comments_data.get('status') == 'success':
                for platform in PLATFORMS:
                    if platform in comments_data:
                        platform_data = comments_data[platform]
                        comments = platform_data.get('comments', [])
                        
                        for comment in comments:
                            all_comments.append({
                                'post_id': post_id,
                                'post_content': post.get('post', ''),
                                'platform': platform,
                                'comment_id': comment.get('commentId') or comment.get('id'),
                                'comment_text': comment.get('comment') or comment.get('text', ''),
                                'author_id': comment.get('from', {}).get('id') if isinstance(comment.get('from'), dict) else comment.get('from'),
                                'author_name': comment.get('from', {}).get('username') or comment.get('from', {}).get('name') if isinstance(comment.get('from'), dict) else None,
                                'created_at': comment.get('created') or comment.get('timestamp'),
                                'likes': comment.get('likes', 0) or comment.get('likeCount', 0),
                                'replies_count': len(comment.get('replies', [])) if comment.get('replies') else 0,
                                'raw_data': comment
                            })

    print(f"💬 Found {len(all_comments)} total comments")

    # Sentiment detection
    def detect_sentiment(text):
        if not text:
            return 'neutral'
        text = text.lower()
        if any(q in text for q in ['?', 'how', 'what', 'when', 'where', 'why', 'can you', 'could you']):
            return 'question'
        if any(w in text for w in ['love', 'great', 'amazing', 'awesome', 'thanks', 'thank you', '❤️', '🔥', '👏']):
            return 'positive'
        if any(w in text for w in ['hate', 'bad', 'terrible', 'awful', 'scam', 'fake', 'spam', '👎']):
            return 'negative'
        return 'neutral'

    # Store comments
    new_count = 0
    updated_count = 0

    for c in all_comments:
        platform = c['platform']
        comment_id = c['comment_id']
        if not comment_id:
            continue
            
        sentiment = detect_sentiment(c['comment_text'])

        # Parse timestamp
        comment_created = None
        if c['created_at']:
            try:
                if isinstance(c['created_at'], str):
                    comment_created = datetime.fromisoformat(c['created_at'].replace('Z', '+00:00'))
            except:
                pass

        # Check if exists
        cursor.execute('''
            SELECT id FROM social_comments 
            WHERE platform = %s AND comment_id = %s
        ''', (platform, comment_id))

        existing = cursor.fetchone()

        if existing:
            cursor.execute('''
                UPDATE social_comments SET
                    likes = %s,
                    replies_count = %s,
                    last_updated_at = NOW(),
                    raw_data = %s
                WHERE platform = %s AND comment_id = %s
            ''', (c['likes'], c['replies_count'], json.dumps(c['raw_data']), platform, comment_id))
            updated_count += 1
        else:
            cursor.execute('''
                INSERT INTO social_comments (
                    post_id, post_content, platform, comment_id, comment_text,
                    author_id, author_name, likes, replies_count,
                    sentiment, comment_created_at, raw_data
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ''', (
                c['post_id'], c['post_content'][:500] if c['post_content'] else None,
                platform, comment_id, c['comment_text'],
                c['author_id'], c['author_name'],
                c['likes'], c['replies_count'],
                sentiment, comment_created,
                json.dumps(c['raw_data'])
            ))
            new_count += 1
            author = c['author_name'] or 'Unknown'
            text_preview = (c['comment_text'] or '')[:40]
            print(f"   🆕 [{platform}] {author}: {text_preview}...")

    conn.commit()
    print(f"✅ Stored: {new_count} new, {updated_count} updated")

    # ========================================
    # PHASE 2: GENERATE & POST REPLIES
    # ========================================
    print("\n🤖 PHASE 2: Generating Replies")
    print("─" * 40)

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

    unreplied = cursor.fetchall()
    
    if not unreplied:
        print("✅ No comments need replies!")
        cursor.close()
        conn.close()
        return {
            "status": "success", 
            "new_comments": new_count, 
            "updated_comments": updated_count,
            "replies_sent": 0
        }

    print(f"📝 {len(unreplied)} comments to respond to")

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
                reply = reply.replace('Reply:', '').strip()
                # Remove surrounding quotes if present
                if reply.startswith('"') and reply.endswith('"'):
                    reply = reply[1:-1]
                return reply
            else:
                print(f"   ⚠️ Claude error: {response.status_code}")
                return None
        except Exception as e:
            print(f"   ⚠️ Claude failed: {e}")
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

    # Process unreplied comments
    replied_count = 0
    errors = 0

    for comment in unreplied:
        db_id, platform, comment_id, comment_text, author_name, sentiment, post_content, post_id = comment
        
        sentiment_emoji = {'question': '❓', 'negative': '😟', 'positive': '😊', 'neutral': '😐'}.get(sentiment, '💬')
        author = author_name or 'Unknown'
        
        print(f"\n   {sentiment_emoji} [{platform.upper()}] @{author}")
        print(f"   💬 \"{comment_text[:60]}{'...' if len(comment_text or '') > 60 else ''}\"")
        
        # Generate reply
        reply = generate_reply(comment_text, post_content, platform)
        
        if not reply:
            errors += 1
            continue
        
        print(f"   🤖 \"{reply[:60]}{'...' if len(reply) > 60 else ''}\"")
        
        # Post reply
        success = post_reply(comment_id, platform, reply)
        
        if success:
            print(f"   ✅ Posted!")
            cursor.execute('''
                UPDATE social_comments 
                SET is_replied = TRUE, last_updated_at = NOW()
                WHERE id = %s
            ''', (db_id,))
            conn.commit()
            replied_count += 1
        else:
            print(f"   ❌ Failed to post")
            errors += 1

    cursor.close()
    conn.close()

    # Summary
    print(f"\n{'=' * 60}")
    print(f"✅ SOCIAL COMMENT MANAGER COMPLETE")
    print(f"   📬 New comments: {new_count}")
    print(f"   🔄 Updated: {updated_count}")
    print(f"   💬 Replies sent: {replied_count}")
    print(f"   ❌ Errors: {errors}")

    return {
        "status": "success",
        "new_comments": new_count,
        "updated_comments": updated_count,
        "replies_sent": replied_count,
        "errors": errors
    }


@app.local_entrypoint()
def main():
    result = run_social_comment_manager.remote()
    print(f"\n🎉 Complete! Result: {result}")

