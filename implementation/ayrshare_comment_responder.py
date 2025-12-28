#!/usr/bin/env python3
"""
Ayrshare Social Comment Responder Agent

AI-powered comment responder that uses Claude to generate contextual, 
brand-appropriate replies to social media comments.

Features:
- Prioritizes questions and negative comments
- Uses Claude for intelligent response generation
- Brand voice consistency
- Automatic reply posting via Ayrshare API
- Database tracking of responses

Usage:
    python3 implementation/ayrshare_comment_responder.py
    python3 implementation/ayrshare_comment_responder.py --auto-reply
    python3 implementation/ayrshare_comment_responder.py --limit 10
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
ANTHROPIC_API_KEY = os.getenv('ANTHROPIC_API_KEY')
DATABASE_URL = os.getenv('DATABASE_URL')
API_BASE_URL = "https://api.ayrshare.com/api"

# Brand voice configuration
BRAND_CONFIG = {
    'name': 'Kevin',
    'tone': 'friendly, helpful, professional, hyped',
    'topics': 'AI, automation, no-code tools, entrepreneurship, Creator OS, No Code Academy',
    'style': 'Keep responses concise (1-2 sentences max). Use emojis sparingly. Be authentic and conversational.',
    'cta': 'Always include BOTH links in every reply - Creator OS (https://creatoros.ca/) AND No Code Academy (https://skool.com/kevs-no-code-academy-3295). Weave them naturally into the response.',
    'products': 'Creator OS (our AI operating system for creators), No Code Academy (our $67/mo training program with 225+ members)',
    'links': {
        'creator_os': 'https://creatoros.ca/',
        'no_code_academy': 'https://skool.com/kevs-no-code-academy-3295'
    }
}

# Own account usernames to exclude - ONLY accounts connected to this Ayrshare profile
# These are the accounts that post content, not external users
OWN_ACCOUNTS = {
    'facebook': ['readyplayercreate.com', 'Readyplayercreate.com'],
    'instagram': ['kevbuildsapps'],
    'linkedin': ['kevin-badi-09b4a3189', 'Kevin Badi'],  # Only the connected LinkedIn
    'threads': ['kev builds apps', 'Kev Builds Apps'],
    'tiktok': ['kevindoesai'],
    'twitter': ['kevin_badii'],  # Only @kevin_badii is connected
    'youtube': ['kevin no code', 'Kevin No Code'],
}

def is_own_account(author, platform):
    """Check if the comment author is one of our own accounts"""
    if not author:
        return False
    author_lower = author.lower().strip().lstrip('@')
    platform_accounts = OWN_ACCOUNTS.get(platform.lower(), [])
    return any(acc.lower() == author_lower for acc in platform_accounts)

if not AYRSHARE_API_KEY:
    raise ValueError("AYRSHARE_API_KEY not found in environment variables")
if not ANTHROPIC_API_KEY:
    raise ValueError("ANTHROPIC_API_KEY not found in environment variables")


def get_ayrshare_headers():
    """Get headers for Ayrshare API requests"""
    headers = {
        'Authorization': f'Bearer {AYRSHARE_API_KEY}',
        'Content-Type': 'application/json'
    }
    if AYRSHARE_PROFILE_KEY:
        headers['Profile-Key'] = AYRSHARE_PROFILE_KEY
    return headers


def get_unreplied_comments(limit=20, priority='all'):
    """
    Get unreplied comments from database, prioritized by type
    
    Priority order: questions > negative > positive > neutral
    """
    if not DATABASE_URL:
        print("❌ DATABASE_URL not set")
        return []
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        # Priority ordering
        query = '''
            SELECT id, platform, comment_id, comment_text, author_name, 
                   sentiment, first_seen_at, post_content, post_id
            FROM social_comments
            WHERE is_replied = FALSE
              AND comment_text IS NOT NULL
              AND LENGTH(comment_text) > 2
        '''
        
        if priority == 'questions':
            query += " AND sentiment = 'question'"
        elif priority == 'negative':
            query += " AND sentiment = 'negative'"
        elif priority == 'engagement':
            query += " AND sentiment IN ('question', 'positive')"
        
        query += '''
            ORDER BY 
                CASE 
                    WHEN sentiment = 'question' THEN 0 
                    WHEN sentiment = 'negative' THEN 1
                    WHEN sentiment = 'positive' THEN 2
                    ELSE 3 
                END,
                first_seen_at ASC
            LIMIT %s
        '''
        
        cursor.execute(query, (limit,))
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        comments = []
        skipped_own = 0
        for row in rows:
            platform = row[1]
            author_name = row[4]
            
            # Skip comments from our own accounts
            if is_own_account(author_name, platform):
                skipped_own += 1
                continue
                
            comments.append({
                'db_id': row[0],
                'platform': platform,
                'comment_id': row[2],
                'comment_text': row[3],
                'author_name': author_name,
                'sentiment': row[5],
                'first_seen_at': row[6],
                'post_content': row[7],
                'post_id': row[8]
            })
        
        if skipped_own > 0:
            print(f"   ⏭️  Skipped {skipped_own} comments from own accounts")
        
        return comments
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        return []


def generate_reply_with_claude(comment, post_content, platform):
    """
    Use Claude to generate a contextual reply
    
    Args:
        comment: The comment text to reply to
        post_content: The original post content for context
        platform: The social platform (for tone adjustment)
    
    Returns:
        str: Generated reply text
    """
    
    # Platform-specific guidelines
    platform_guidelines = {
        'twitter': 'Keep under 280 characters. Be punchy.',
        'instagram': 'Can use more emojis. Keep friendly and visual.',
        'facebook': 'Can be slightly longer. Professional but warm.',
        'linkedin': 'More professional tone. Avoid emojis.',
        'tiktok': 'Casual, trendy language. Emojis welcome.',
        'youtube': 'Can be more detailed. Thank viewers.'
    }
    
    platform_guide = platform_guidelines.get(platform, 'Keep it friendly and concise.')
    
    prompt = f"""You are a social media manager responding to comments as {BRAND_CONFIG['name']}.

BRAND VOICE:
- Tone: {BRAND_CONFIG['tone']}
- Topics: {BRAND_CONFIG['topics']}
- Style: {BRAND_CONFIG['style']}
- Products: {BRAND_CONFIG['products']}

REQUIRED LINKS (include BOTH in your reply):
1. Creator OS: {BRAND_CONFIG['links']['creator_os']}
2. No Code Academy: {BRAND_CONFIG['links']['no_code_academy']}

PLATFORM: {platform.upper()}
Platform guidelines: {platform_guide}

ORIGINAL POST:
{post_content[:500] if post_content else 'No post content available'}

COMMENT TO REPLY TO:
"{comment}"

Generate a natural reply that includes BOTH links above. Weave them in naturally.
Do NOT include any prefixes like "Reply:" or quotation marks.
Just output the reply text directly, ready to post."""

    try:
        response = requests.post(
            'https://api.anthropic.com/v1/messages',
            headers={
                'x-api-key': ANTHROPIC_API_KEY,
                'anthropic-version': '2023-06-01',
                'content-type': 'application/json'
            },
            json={
                'model': 'claude-sonnet-4-20250514',
                'max_tokens': 150,
                'messages': [
                    {'role': 'user', 'content': prompt}
                ]
            }
        )
        
        if response.status_code == 200:
            data = response.json()
            reply = data['content'][0]['text'].strip()
            # Clean up any accidental prefixes
            reply = reply.replace('Reply:', '').replace('"', '').strip()
            return reply
        else:
            print(f"❌ Claude API error: {response.status_code}")
            print(f"   {response.text[:200]}")
            return None
            
    except Exception as e:
        print(f"❌ Claude request failed: {e}")
        return None


def post_reply_to_ayrshare(comment_id, platform, reply_text):
    """
    Reply to a specific comment via Ayrshare API
    
    Args:
        comment_id: The platform's native comment ID (e.g., Twitter tweet ID)
        platform: Platform name
        reply_text: The reply message
    
    Returns:
        dict: API response or None on failure
    """
    headers = get_ayrshare_headers()
    
    # Use comments/reply endpoint with searchPlatformId to reply to specific comment
    url = f"{API_BASE_URL}/comments/reply"
    payload = {
        'commentId': comment_id,  # Platform's native comment ID
        'platforms': [platform],
        'comment': reply_text,
        'searchPlatformId': True  # Required to use platform's native ID
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload)
        
        if response.status_code == 200:
            result = response.json()
            if result.get('status') == 'success':
                return result
            else:
                print(f"❌ API returned error: {result}")
                return None
        else:
            print(f"❌ Ayrshare API error: {response.status_code}")
            print(f"   {response.text[:200]}")
            return None
            
    except Exception as e:
        print(f"❌ Ayrshare request failed: {e}")
        return None


def mark_comment_replied(db_id, reply_text=None):
    """Mark a comment as replied in the database"""
    if not DATABASE_URL:
        return False
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE social_comments 
            SET is_replied = TRUE, 
                last_updated_at = NOW()
            WHERE id = %s
        ''', (db_id,))
        
        conn.commit()
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Failed to mark as replied: {e}")
        return False


def process_comments(limit=10, auto_reply=False, dry_run=False):
    """
    Main workflow: fetch unreplied comments, generate replies, optionally post
    
    Args:
        limit: Max comments to process
        auto_reply: If True, automatically post replies
        dry_run: If True, show replies but don't post
    """
    print("\n🤖 SOCIAL COMMENT RESPONDER")
    print("=" * 60)
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"🔧 Mode: {'AUTO-REPLY' if auto_reply else 'DRY RUN' if dry_run else 'PREVIEW'}")
    print()
    
    # Get unreplied comments
    comments = get_unreplied_comments(limit=limit)
    
    if not comments:
        print("✅ No unreplied comments found!")
        return {'processed': 0, 'replied': 0, 'errors': 0}
    
    print(f"📬 Found {len(comments)} unreplied comments")
    print()
    
    processed = 0
    replied = 0
    errors = 0
    
    for i, c in enumerate(comments, 1):
        sentiment_emoji = {
            'question': '❓',
            'negative': '😟',
            'positive': '😊',
            'neutral': '😐'
        }.get(c['sentiment'], '💬')
        
        author = c['author_name'] or 'Unknown'
        
        print(f"{'─' * 60}")
        print(f"📝 Comment {i}/{len(comments)}")
        print(f"   {sentiment_emoji} [{c['platform'].upper()}] @{author}")
        print(f"   💬 \"{c['comment_text'][:100]}{'...' if len(c['comment_text'] or '') > 100 else ''}\"")
        
        # Generate reply
        reply = generate_reply_with_claude(
            comment=c['comment_text'],
            post_content=c['post_content'],
            platform=c['platform']
        )
        
        if not reply:
            print(f"   ❌ Failed to generate reply")
            errors += 1
            continue
        
        print(f"   🤖 Reply: \"{reply}\"")
        
        processed += 1
        
        if auto_reply and not dry_run:
            # Reply to the specific comment using platform's native comment ID
            result = post_reply_to_ayrshare(
                comment_id=c['comment_id'],  # Platform's native comment ID
                platform=c['platform'],
                reply_text=reply
            )
            
            if result:
                print(f"   ✅ Reply posted successfully!")
                mark_comment_replied(c['db_id'], reply)
                replied += 1
            else:
                print(f"   ❌ Failed to post reply")
                errors += 1
        elif dry_run:
            print(f"   🔍 [DRY RUN - not posting]")
        else:
            print(f"   ⏸️  [Preview only - use --auto-reply to post]")
        
        print()
    
    # Summary
    print("=" * 60)
    print("📊 SUMMARY")
    print(f"   📝 Processed: {processed}")
    print(f"   ✅ Replied: {replied}")
    print(f"   ❌ Errors: {errors}")
    
    return {
        'processed': processed,
        'replied': replied,
        'errors': errors
    }


def main():
    parser = argparse.ArgumentParser(description='Ayrshare Social Comment Responder')
    parser.add_argument('--auto-reply', action='store_true', help='Automatically post replies')
    parser.add_argument('--dry-run', action='store_true', help='Generate replies but do not post')
    parser.add_argument('--limit', type=int, default=10, help='Max comments to process')
    parser.add_argument('--priority', choices=['all', 'questions', 'negative', 'engagement'],
                        default='all', help='Filter by priority type')
    
    args = parser.parse_args()
    
    print("🚀 Ayrshare Social Comment Responder")
    print(f"🎯 Brand: {BRAND_CONFIG['name']}")
    
    result = process_comments(
        limit=args.limit,
        auto_reply=args.auto_reply,
        dry_run=args.dry_run
    )
    
    print("\n✅ Done!")
    return result


if __name__ == "__main__":
    main()

