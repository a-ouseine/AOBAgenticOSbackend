#!/usr/bin/env python3
"""
Ayrshare Social Comment Checker Agent

Monitors and retrieves comments across all connected social media platforms.
Stores comments in database for tracking, analysis, and response automation.

Features:
- Fetch comments from all platforms (Facebook, Instagram, TikTok, YouTube, etc.)
- Store comments in database with deduplication
- Track new vs seen comments
- Optional: auto-reply capabilities
- Daily summary of engagement

Table: social_comments

Usage:
    python3 implementation/ayrshare_comment_checker.py
    python3 implementation/ayrshare_comment_checker.py --store
    python3 implementation/ayrshare_comment_checker.py --recent 50
"""

import os
import json
import requests
import psycopg2
from datetime import datetime, date, timedelta
from dotenv import load_dotenv
import argparse

load_dotenv()

# Configuration
AYRSHARE_API_KEY = os.getenv('AYRSHARE_API_KEY')
AYRSHARE_PROFILE_KEY = os.getenv('AYRSHARE_PROFILE_KEY')
DATABASE_URL = os.getenv('DATABASE_URL')
API_BASE_URL = "https://api.ayrshare.com/api"

PLATFORMS = ['facebook', 'instagram', 'linkedin', 'tiktok', 'twitter', 'youtube']

if not AYRSHARE_API_KEY:
    raise ValueError("AYRSHARE_API_KEY not found in environment variables")


def get_headers():
    """Get headers for Ayrshare API requests"""
    headers = {
        'Authorization': f'Bearer {AYRSHARE_API_KEY}',
        'Content-Type': 'application/json'
    }
    if AYRSHARE_PROFILE_KEY:
        headers['Profile-Key'] = AYRSHARE_PROFILE_KEY
    return headers


def get_post_history(limit=50, status='success'):
    """
    Get post history to retrieve post IDs for comment fetching
    
    Args:
        limit: Maximum number of posts to retrieve
        status: Filter by status (success, error, scheduled, pending)
    
    Returns:
        list: List of post objects with IDs and platform info
    """
    url = f"{API_BASE_URL}/history"
    headers = get_headers()
    params = {
        'limit': limit,
        'status': status
    }
    
    print(f"📜 Fetching post history (limit: {limit})...")
    
    try:
        response = requests.get(url, headers=headers, params=params)
        
        if response.status_code == 200:
            data = response.json()
            # API returns 'history' key, not 'posts'
            posts = data if isinstance(data, list) else data.get('history', data.get('posts', []))
            print(f"✅ Found {len(posts)} posts in history")
            return posts
        else:
            print(f"❌ Failed to fetch history: {response.status_code}")
            print(f"   Response: {response.text[:200]}")
            return []
            
    except requests.RequestException as e:
        print(f"❌ Request failed: {e}")
        return []


def get_comments_for_post(post_id, platform=None):
    """
    Get comments for a specific post
    
    Args:
        post_id: Ayrshare post ID or social post ID
        platform: Optional platform filter
    
    Returns:
        dict: Comments data with platform-specific comment arrays
    """
    url = f"{API_BASE_URL}/comments/{post_id}"
    headers = get_headers()
    
    try:
        response = requests.get(url, headers=headers)
        
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            return None  # Post not found or no comments
        else:
            print(f"   ⚠️  Error fetching comments for {post_id}: {response.status_code}")
            return None
            
    except requests.RequestException as e:
        print(f"   ❌ Request failed for {post_id}: {e}")
        return None


def fetch_all_comments(limit=50):
    """
    Fetch comments from all recent posts across all platforms
    
    Args:
        limit: Number of recent posts to check
    
    Returns:
        list: All comments with metadata
    """
    print("\n🔍 FETCHING COMMENTS FROM ALL PLATFORMS")
    print("=" * 60)
    
    # Get post history
    posts = get_post_history(limit=limit)
    
    if not posts:
        print("⚠️  No posts found in history")
        return []
    
    all_comments = []
    posts_with_comments = 0
    
    for i, post in enumerate(posts):
        post_id = post.get('id') or post.get('_id')
        post_content = post.get('post', '')[:50]
        platforms = post.get('platforms', [])
        created = post.get('created') or post.get('createdAt')
        
        if not post_id:
            continue
            
        # Get comments for this post
        comments_data = get_comments_for_post(post_id)
        
        if comments_data and comments_data.get('status') == 'success':
            # Process comments from each platform
            for platform in PLATFORMS:
                if platform in comments_data:
                    platform_data = comments_data[platform]
                    # Handle both formats: list directly or dict with 'comments' key
                    if isinstance(platform_data, list):
                        comments = platform_data
                    else:
                        comments = platform_data.get('comments', [])
                    
                    if comments:
                        posts_with_comments += 1
                        print(f"   💬 {platform}: {len(comments)} comments on post '{post_content}...'")
                        
                        for comment in comments:
                            # Extract author info - handle different API formats
                            author_from = comment.get('from', {})
                            if isinstance(author_from, dict):
                                author_id = author_from.get('id')
                                author_name = author_from.get('username') or author_from.get('name')
                            else:
                                author_id = author_from or comment.get('id')
                                author_name = comment.get('userName') or comment.get('name') or comment.get('username')
                            
                            all_comments.append({
                                'post_id': post_id,
                                'post_content': post.get('post', ''),
                                'post_created': created,
                                'platform': platform,
                                'comment_id': comment.get('commentId') or comment.get('id'),
                                'comment_text': comment.get('comment') or comment.get('text', ''),
                                'author_id': author_id,
                                'author_name': author_name,
                                'created_at': comment.get('created') or comment.get('timestamp'),
                                'likes': comment.get('likes', 0) or comment.get('likeCount', 0),
                                'replies_count': len(comment.get('replies', [])) if comment.get('replies') else 0,
                                'raw_data': comment
                            })
        
        # Progress indicator
        if (i + 1) % 10 == 0:
            print(f"   📊 Checked {i + 1}/{len(posts)} posts...")
    
    print(f"\n✅ Found {len(all_comments)} total comments from {posts_with_comments} posts")
    return all_comments


def ensure_table_exists(cursor):
    """Create the social_comments table if it doesn't exist"""
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS social_comments (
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
        
        CREATE INDEX IF NOT EXISTS idx_comments_platform ON social_comments(platform);
        CREATE INDEX IF NOT EXISTS idx_comments_post_id ON social_comments(post_id);
        CREATE INDEX IF NOT EXISTS idx_comments_created ON social_comments(comment_created_at);
        CREATE INDEX IF NOT EXISTS idx_comments_is_replied ON social_comments(is_replied);
        CREATE INDEX IF NOT EXISTS idx_comments_first_seen ON social_comments(first_seen_at);
    ''')


def detect_sentiment(comment_text):
    """
    Simple sentiment detection based on keywords
    Returns: positive, negative, neutral, or question
    """
    if not comment_text:
        return 'neutral'
    
    text = comment_text.lower()
    
    # Question detection
    question_indicators = ['?', 'how', 'what', 'when', 'where', 'why', 'can you', 'could you', 'do you', 'is there']
    if any(q in text for q in question_indicators):
        return 'question'
    
    # Positive indicators
    positive_words = ['love', 'great', 'amazing', 'awesome', 'thanks', 'thank you', 'helpful', 'excellent', 
                      'fantastic', 'wonderful', '❤️', '🔥', '👏', '💯', '👍', 'best', 'perfect']
    if any(word in text for word in positive_words):
        return 'positive'
    
    # Negative indicators
    negative_words = ['hate', 'bad', 'terrible', 'awful', 'worst', 'disappointed', 'annoying', 
                      'scam', 'fake', 'spam', 'unsubscribe', 'stop', '👎', 'waste']
    if any(word in text for word in negative_words):
        return 'negative'
    
    return 'neutral'


def store_comments(all_comments):
    """Store comments in database with deduplication"""
    if not DATABASE_URL:
        print("❌ DATABASE_URL not set")
        return None
    
    if not all_comments:
        print("⚠️  No comments to store")
        return {'new': 0, 'updated': 0}
    
    print("\n💾 Storing comments in database...")
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        # Ensure table exists
        ensure_table_exists(cursor)
        conn.commit()
        
        new_count = 0
        updated_count = 0
        
        for c in all_comments:
            platform = c['platform']
            comment_id = c['comment_id']
            sentiment = detect_sentiment(c['comment_text'])
            
            # Parse comment created timestamp
            comment_created = None
            if c['created_at']:
                try:
                    if isinstance(c['created_at'], str):
                        comment_created = datetime.fromisoformat(c['created_at'].replace('Z', '+00:00'))
                except:
                    pass
            
            # Check if comment exists
            cursor.execute('''
                SELECT id FROM social_comments 
                WHERE platform = %s AND comment_id = %s
            ''', (platform, comment_id))
            
            existing = cursor.fetchone()
            
            if existing:
                # Update existing comment (likes, replies might change)
                cursor.execute('''
                    UPDATE social_comments SET
                        likes = %s,
                        replies_count = %s,
                        last_updated_at = NOW(),
                        raw_data = %s
                    WHERE platform = %s AND comment_id = %s
                ''', (
                    c['likes'], c['replies_count'],
                    json.dumps(c['raw_data']),
                    platform, comment_id
                ))
                updated_count += 1
            else:
                # Insert new comment
                cursor.execute('''
                    INSERT INTO social_comments (
                        post_id, post_content, post_created,
                        platform, comment_id, comment_text,
                        author_id, author_name,
                        likes, replies_count,
                        sentiment, comment_created_at,
                        raw_data
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ''', (
                    c['post_id'], c['post_content'][:500] if c['post_content'] else None, 
                    c['post_created'],
                    platform, comment_id, c['comment_text'],
                    c['author_id'], c['author_name'],
                    c['likes'], c['replies_count'],
                    sentiment, comment_created,
                    json.dumps(c['raw_data'])
                ))
                new_count += 1
                
                # Log new comments
                author = c['author_name'] or c['author_id'] or 'Unknown'
                text_preview = (c['comment_text'] or '')[:50]
                print(f"   🆕 [{platform}] {author}: {text_preview}...")
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"\n✅ Stored {new_count} new comments, updated {updated_count} existing")
        return {'new': new_count, 'updated': updated_count}
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        import traceback
        traceback.print_exc()
        return None


def get_unreplied_comments(limit=20):
    """Get comments that haven't been replied to yet"""
    if not DATABASE_URL:
        print("❌ DATABASE_URL not set")
        return []
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, platform, comment_id, comment_text, author_name, 
                   sentiment, first_seen_at, post_content
            FROM social_comments
            WHERE is_replied = FALSE
            ORDER BY 
                CASE WHEN sentiment = 'question' THEN 0 
                     WHEN sentiment = 'negative' THEN 1
                     WHEN sentiment = 'positive' THEN 2
                     ELSE 3 END,
                first_seen_at DESC
            LIMIT %s
        ''', (limit,))
        
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        comments = []
        for row in rows:
            comments.append({
                'id': row[0],
                'platform': row[1],
                'comment_id': row[2],
                'comment_text': row[3],
                'author_name': row[4],
                'sentiment': row[5],
                'first_seen_at': row[6],
                'post_content': row[7]
            })
        
        return comments
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        return []


def reply_to_comment(comment_id, platform, reply_text):
    """
    Reply to a specific comment
    
    Args:
        comment_id: The comment ID to reply to
        platform: Platform name (facebook, instagram, etc.)
        reply_text: The reply message
    
    Returns:
        dict: API response
    """
    url = f"{API_BASE_URL}/comments/reply/{comment_id}"
    headers = get_headers()
    payload = {
        'platforms': [platform],
        'comment': reply_text
    }
    
    print(f"💬 Replying to comment {comment_id} on {platform}...")
    
    try:
        response = requests.post(url, headers=headers, json=payload)
        
        if response.status_code == 200:
            print(f"✅ Reply sent successfully")
            return response.json()
        else:
            print(f"❌ Failed to reply: {response.status_code}")
            print(f"   Response: {response.text[:200]}")
            return None
            
    except requests.RequestException as e:
        print(f"❌ Request failed: {e}")
        return None


def mark_comment_replied(comment_id, platform):
    """Mark a comment as replied in the database"""
    if not DATABASE_URL:
        return False
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE social_comments 
            SET is_replied = TRUE, last_updated_at = NOW()
            WHERE platform = %s AND comment_id = %s
        ''', (platform, comment_id))
        
        conn.commit()
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Failed to mark as replied: {e}")
        return False


def display_summary(all_comments):
    """Display a summary of comments by platform and sentiment"""
    print("\n" + "=" * 60)
    print("📊 COMMENT SUMMARY")
    print("=" * 60)
    print(f"📅 Date: {date.today()}")
    print()
    
    if not all_comments:
        print("No comments found.")
        return
    
    # Group by platform
    by_platform = {}
    by_sentiment = {'positive': 0, 'negative': 0, 'neutral': 0, 'question': 0}
    
    for c in all_comments:
        platform = c['platform']
        if platform not in by_platform:
            by_platform[platform] = []
        by_platform[platform].append(c)
        
        sentiment = detect_sentiment(c['comment_text'])
        by_sentiment[sentiment] += 1
    
    # Display by platform
    print("📱 BY PLATFORM:")
    for platform, comments in sorted(by_platform.items(), key=lambda x: -len(x[1])):
        print(f"   {platform.upper()}: {len(comments)} comments")
    
    print()
    print("🎭 BY SENTIMENT:")
    print(f"   ❓ Questions: {by_sentiment['question']}")
    print(f"   😊 Positive: {by_sentiment['positive']}")
    print(f"   😐 Neutral: {by_sentiment['neutral']}")
    print(f"   😟 Negative: {by_sentiment['negative']}")
    
    # Show recent notable comments
    print()
    print("💬 RECENT NOTABLE COMMENTS:")
    
    # Prioritize questions and negatives
    notable = sorted(all_comments, key=lambda x: (
        0 if detect_sentiment(x['comment_text']) == 'question' else
        1 if detect_sentiment(x['comment_text']) == 'negative' else 2
    ))[:5]
    
    for c in notable:
        author = c['author_name'] or c['author_id'] or 'Unknown'
        text = (c['comment_text'] or '')[:60]
        sentiment = detect_sentiment(c['comment_text'])
        sentiment_emoji = {'positive': '😊', 'negative': '😟', 'neutral': '😐', 'question': '❓'}[sentiment]
        print(f"   {sentiment_emoji} [{c['platform']}] {author}: {text}...")
    
    print()


def main():
    parser = argparse.ArgumentParser(description='Ayrshare Social Comment Checker')
    parser.add_argument('--store', action='store_true', help='Store comments in database')
    parser.add_argument('--recent', type=int, default=50, help='Number of recent posts to check')
    parser.add_argument('--unreplied', action='store_true', help='Show unreplied comments')
    
    args = parser.parse_args()
    
    print("🚀 Ayrshare Social Comment Checker")
    print("=" * 60)
    print(f"📅 Date: {date.today()}")
    print(f"📝 Checking last {args.recent} posts for comments")
    
    if args.unreplied:
        # Just show unreplied comments from database
        print("\n📬 UNREPLIED COMMENTS:")
        unreplied = get_unreplied_comments(limit=20)
        if unreplied:
            for c in unreplied:
                sentiment_emoji = {'positive': '😊', 'negative': '😟', 'neutral': '😐', 'question': '❓'}.get(c['sentiment'], '💬')
                author = c['author_name'] or 'Unknown'
                text = (c['comment_text'] or '')[:60]
                print(f"   {sentiment_emoji} [{c['platform']}] {author}: {text}...")
            print(f"\n📊 Total: {len(unreplied)} unreplied comments")
        else:
            print("   ✅ All caught up! No unreplied comments.")
        return
    
    # Fetch all comments
    all_comments = fetch_all_comments(limit=args.recent)
    
    # Store in database if requested
    if args.store:
        store_comments(all_comments)
    
    # Display summary
    display_summary(all_comments)
    
    print("✅ Done!")


if __name__ == "__main__":
    main()

