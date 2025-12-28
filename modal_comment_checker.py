"""
Modal Cron Job: Social Comment Checker

Monitors comments across all social media platforms every 15 minutes.
Stores new comments in database for tracking and response.

Schedule: Every 15 minutes

Deploy: modal deploy modal_comment_checker.py
Test:   modal run modal_comment_checker.py
"""

import modal
import json

app = modal.App("social-comment-checker")

image = modal.Image.debian_slim(python_version="3.11").pip_install(
    "requests",
    "psycopg2-binary",
)

PLATFORMS = ['facebook', 'instagram', 'linkedin', 'tiktok', 'twitter', 'youtube']


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("agenticos-secrets")],
    schedule=modal.Cron("*/15 * * * *"),  # Every 15 minutes
    timeout=300,
)
def run_comment_checker():
    """Fetch and store comments from all social platforms"""
    import os
    import requests
    import psycopg2
    from datetime import datetime, date

    print("🚀 Social Comment Checker - Modal Cron Job")
    print("=" * 60)
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("⏰ Schedule: Every 15 minutes")

    api_key = os.environ['AYRSHARE_API_KEY']
    profile_key = os.environ.get('AYRSHARE_PROFILE_KEY', '')
    database_url = os.environ['DATABASE_URL']

    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    if profile_key:
        headers['Profile-Key'] = profile_key

    # Step 1: Get post history
    print("\n📜 Fetching recent posts...")
    history_response = requests.get(
        'https://api.ayrshare.com/api/history',
        headers=headers,
        params={'limit': 30, 'status': 'success'}
    )

    if history_response.status_code != 200:
        print(f"❌ Failed to fetch history: {history_response.status_code}")
        return {"status": "error", "error": "Failed to fetch history"}

    posts = history_response.json()
    if isinstance(posts, dict):
        posts = posts.get('posts', [])
    
    print(f"✅ Found {len(posts)} recent posts")

    # Step 2: Fetch comments for each post
    all_comments = []
    posts_with_comments = 0

    for post in posts:
        post_id = post.get('id') or post.get('_id')
        if not post_id:
            continue

        comments_response = requests.get(
            f'https://api.ayrshare.com/api/comments/{post_id}',
            headers=headers
        )

        if comments_response.status_code == 200:
            comments_data = comments_response.json()
            
            if comments_data.get('status') == 'success':
                for platform in PLATFORMS:
                    if platform in comments_data:
                        platform_data = comments_data[platform]
                        comments = platform_data.get('comments', [])
                        
                        if comments:
                            posts_with_comments += 1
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

    print(f"💬 Found {len(all_comments)} comments from {posts_with_comments} posts")

    if not all_comments:
        print("ℹ️  No comments found")
        return {"status": "success", "new_comments": 0, "updated_comments": 0}

    # Step 3: Store in database
    print("\n💾 Storing comments in database...")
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

    new_count = 0
    updated_count = 0

    def detect_sentiment(text):
        if not text:
            return 'neutral'
        text = text.lower()
        if any(q in text for q in ['?', 'how', 'what', 'when', 'where', 'why', 'can you']):
            return 'question'
        if any(w in text for w in ['love', 'great', 'amazing', 'awesome', 'thanks', '❤️', '🔥']):
            return 'positive'
        if any(w in text for w in ['hate', 'bad', 'terrible', 'awful', 'scam', 'fake', '👎']):
            return 'negative'
        return 'neutral'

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
            
            # Log new comments
            author = c['author_name'] or 'Unknown'
            text_preview = (c['comment_text'] or '')[:40]
            print(f"   🆕 [{platform}] {author}: {text_preview}...")

    conn.commit()

    # Get summary stats
    cursor.execute('''
        SELECT 
            COUNT(*) as total,
            COUNT(*) FILTER (WHERE sentiment = 'question') as questions,
            COUNT(*) FILTER (WHERE sentiment = 'negative') as negative,
            COUNT(*) FILTER (WHERE is_replied = FALSE) as unreplied
        FROM social_comments
        WHERE first_seen_at > NOW() - INTERVAL '24 hours'
    ''')
    stats = cursor.fetchone()

    cursor.close()
    conn.close()

    print(f"\n{'='*60}")
    print(f"✅ COMMENT CHECK COMPLETE")
    print(f"   🆕 New comments: {new_count}")
    print(f"   🔄 Updated: {updated_count}")
    if stats:
        print(f"\n📊 LAST 24 HOURS:")
        print(f"   💬 Total: {stats[0]}")
        print(f"   ❓ Questions: {stats[1]}")
        print(f"   😟 Negative: {stats[2]}")
        print(f"   📬 Unreplied: {stats[3]}")

    return {
        "status": "success",
        "new_comments": new_count,
        "updated_comments": updated_count,
        "total_processed": len(all_comments)
    }


@app.local_entrypoint()
def main():
    result = run_comment_checker.remote()
    print(f"\n🎉 Complete! Result: {result}")

