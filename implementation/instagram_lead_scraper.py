#!/usr/bin/env python3
"""
Instagram Lead Scraper - End-to-End Workflow

Complete pipeline for scraping Instagram post likers:
1. Monitor target Instagram account for new posts
2. Send post URLs to PhantomBuster for like scraping
3. Check PhantomBuster results for new leads
4. Process leads into the DM agent pipeline

PhantomBuster Phantom ID: 6012275992389916 (Instagram Post Likers)

Usage:
    # Check for new posts and send to PhantomBuster
    python3 implementation/instagram_lead_scraper.py --monitor @target_account
    
    # Check PhantomBuster for new leads
    python3 implementation/instagram_lead_scraper.py --check-results
    
    # Process new leads into DM pipeline
    python3 implementation/instagram_lead_scraper.py --process-leads
    
    # Full workflow
    python3 implementation/instagram_lead_scraper.py --full-workflow @target_account
"""

import os
import sys
import json
import time
import requests
import psycopg2
from datetime import datetime, date, timedelta
from dotenv import load_dotenv
import argparse
from typing import Optional, List, Dict

load_dotenv()

# Configuration
PHANTOMBUSTER_API_KEY = os.getenv('PHANTOMBUSTER_API_KEY')
INSTAGRAM_LIKER_PHANTOM_ID = os.getenv('INSTAGRAM_LIKER_PHANTOM_ID', '6012275992389916')
DATABASE_URL = os.getenv('DATABASE_URL')
API_BASE_URL = "https://api.phantombuster.com/api/v2"

# Target accounts to monitor (can be overridden)
DEFAULT_TARGET_ACCOUNTS = ['@kevbuildsapps']

if not PHANTOMBUSTER_API_KEY:
    raise ValueError("PHANTOMBUSTER_API_KEY not found in environment variables")


def get_phantombuster_headers():
    """Get headers for PhantomBuster API requests"""
    return {
        'X-Phantombuster-Key-1': PHANTOMBUSTER_API_KEY,
        'Content-Type': 'application/json'
    }


# ============================================================
# PART 1: Instagram Post Monitor (Playwright)
# ============================================================

def get_latest_posts_playwright(username: str, max_posts: int = 3) -> List[Dict]:
    """
    Use Playwright to get the latest posts from an Instagram account.
    
    Args:
        username: Instagram username (with or without @)
        max_posts: Maximum number of posts to retrieve
    
    Returns:
        List of post dicts with url, timestamp, shortcode
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("❌ Playwright not installed. Run: pip install playwright && playwright install chromium")
        return []
    
    username = username.replace('@', '').strip()
    profile_url = f"https://www.instagram.com/{username}/"
    
    print(f"🔍 Checking Instagram profile: @{username}")
    
    posts = []
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
            )
            page = context.new_page()
            
            # Go to profile
            page.goto(profile_url, wait_until='networkidle', timeout=30000)
            time.sleep(2)
            
            # Find post links
            post_links = page.query_selector_all('a[href*="/p/"]')
            
            seen_urls = set()
            for link in post_links[:max_posts * 2]:  # Get extra in case of duplicates
                href = link.get_attribute('href')
                if href and '/p/' in href and href not in seen_urls:
                    seen_urls.add(href)
                    
                    # Build full URL
                    if href.startswith('/'):
                        full_url = f"https://www.instagram.com{href}"
                    else:
                        full_url = href
                    
                    # Extract shortcode
                    shortcode = href.split('/p/')[1].split('/')[0] if '/p/' in href else None
                    
                    posts.append({
                        'url': full_url,
                        'shortcode': shortcode,
                        'username': username,
                        'scraped_at': datetime.now().isoformat()
                    })
                    
                    if len(posts) >= max_posts:
                        break
            
            browser.close()
            
    except Exception as e:
        print(f"❌ Playwright error: {e}")
        return []
    
    print(f"✅ Found {len(posts)} posts")
    for i, post in enumerate(posts, 1):
        print(f"   {i}. {post['url']}")
    
    return posts


def get_stored_posts(username: str) -> List[str]:
    """Get previously stored post URLs for this username"""
    if not DATABASE_URL:
        return []
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT post_url FROM instagram_monitored_posts 
            WHERE username = %s
        ''', (username,))
        
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return [row[0] for row in rows]
        
    except Exception as e:
        print(f"⚠️ DB error getting stored posts: {e}")
        return []


def store_new_post(post: Dict) -> bool:
    """Store a new post in the database"""
    if not DATABASE_URL:
        return False
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        # Ensure table exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS instagram_monitored_posts (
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
            CREATE INDEX IF NOT EXISTS idx_monitored_posts_username 
                ON instagram_monitored_posts(username);
        ''')
        
        cursor.execute('''
            INSERT INTO instagram_monitored_posts (username, post_url, shortcode)
            VALUES (%s, %s, %s)
            ON CONFLICT (post_url) DO NOTHING
            RETURNING id
        ''', (post['username'], post['url'], post.get('shortcode')))
        
        result = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        return result is not None
        
    except Exception as e:
        print(f"⚠️ DB error storing post: {e}")
        return False


# ============================================================
# PART 2: PhantomBuster Launcher
# ============================================================

def launch_phantom_for_post(post_url: str) -> Optional[Dict]:
    """
    Launch PhantomBuster Instagram Post Likers phantom for a specific post.
    
    Args:
        post_url: Full Instagram post URL
    
    Returns:
        API response or None on failure
    """
    print(f"🚀 Launching PhantomBuster for: {post_url}")
    
    # Launch the phantom with the post URL
    url = f"{API_BASE_URL}/agents/launch"
    headers = get_phantombuster_headers()
    
    payload = {
        'id': INSTAGRAM_LIKER_PHANTOM_ID,
        'argument': {
            'spreadsheetUrl': post_url,  # Post URL as input
            'numberOfLikersPerPost': 1000,  # Adjust as needed
        }
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload)
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Phantom launched successfully!")
            print(f"   Container ID: {data.get('containerId', 'N/A')}")
            return data
        else:
            print(f"❌ Failed to launch phantom: {response.status_code}")
            print(f"   Response: {response.text[:200]}")
            return None
            
    except Exception as e:
        print(f"❌ Request failed: {e}")
        return None


def update_post_phantom_sent(post_url: str):
    """Mark a post as sent to PhantomBuster"""
    if not DATABASE_URL:
        return
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE instagram_monitored_posts 
            SET phantom_sent = TRUE, phantom_sent_at = NOW()
            WHERE post_url = %s
        ''', (post_url,))
        
        conn.commit()
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"⚠️ DB error updating post: {e}")


# ============================================================
# PART 3: PhantomBuster Result Checker
# ============================================================

def fetch_phantom_results() -> Optional[List[Dict]]:
    """
    Fetch the latest results from the Instagram Post Likers phantom.
    
    Returns:
        List of liker profiles or None on failure
    """
    print(f"\n🔍 Fetching results from PhantomBuster...")
    print(f"   Phantom ID: {INSTAGRAM_LIKER_PHANTOM_ID}")
    
    url = f"{API_BASE_URL}/agents/fetch-output"
    params = {'id': INSTAGRAM_LIKER_PHANTOM_ID}
    headers = get_phantombuster_headers()
    
    try:
        response = requests.get(url, params=params, headers=headers)
        
        if response.status_code != 200:
            print(f"❌ API Error {response.status_code}: {response.text}")
            return None
        
        data = response.json()
        output = data.get('output', '')
        
        # Find result JSON URL
        result_json_url = None
        for line in output.split('\n'):
            if 'JSON saved at' in line and 'https://' in line:
                start = line.find('https://')
                end = line.find(' ', start) if line.find(' ', start) != -1 else len(line)
                result_json_url = line[start:end].strip()
                break
        
        # Fallback to S3 URL pattern
        if not result_json_url:
            agent_info = requests.get(
                f"{API_BASE_URL}/agents/fetch",
                params={'id': INSTAGRAM_LIKER_PHANTOM_ID},
                headers=headers
            )
            if agent_info.status_code == 200:
                agent_data = agent_info.json()
                org_folder = agent_data.get('orgS3Folder', '')
                s3_folder = agent_data.get('s3Folder', '')
                if org_folder and s3_folder:
                    result_json_url = f"https://phantombuster.s3.amazonaws.com/{org_folder}/{s3_folder}/result.json"
        
        if not result_json_url:
            print("❌ No result JSON URL found")
            return None
        
        print(f"📄 Fetching from: {result_json_url}")
        
        # Fetch the actual results
        json_response = requests.get(result_json_url)
        if json_response.status_code != 200:
            print(f"❌ Failed to fetch JSON: {json_response.status_code}")
            return None
        
        profiles = json_response.json()
        print(f"✅ Retrieved {len(profiles)} liker profiles")
        
        return profiles
        
    except Exception as e:
        print(f"❌ Error fetching results: {e}")
        return None


def store_leads_from_phantom(profiles: List[Dict], campaign_name: str = "instagram_likers") -> Dict:
    """
    Store PhantomBuster liker profiles as leads in the database.
    
    Args:
        profiles: List of liker profiles from PhantomBuster
        campaign_name: Campaign name for tracking
    
    Returns:
        Stats dict with counts
    """
    if not DATABASE_URL:
        return {"stored": 0, "skipped": 0, "error": "No database connection"}
    
    print(f"\n💾 Storing leads in database...")
    
    stats = {"new": 0, "existing": 0, "errors": 0}
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        # Ensure table exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS instagram_leads (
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
            CREATE INDEX IF NOT EXISTS idx_instagram_leads_username 
                ON instagram_leads(username);
            CREATE INDEX IF NOT EXISTS idx_instagram_leads_contacted 
                ON instagram_leads(contacted);
        ''')
        conn.commit()
        
        for profile in profiles:
            username = profile.get('username', '').strip()
            if not username:
                continue
            
            # Clean username
            username = username.replace('@', '').strip()
            
            try:
                cursor.execute('''
                    INSERT INTO instagram_leads (
                        username, full_name, profile_url, profile_picture_url,
                        instagram_id, is_verified, source_photo_url, scraped_at,
                        campaign_name
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (username) DO NOTHING
                    RETURNING id
                ''', (
                    username,
                    profile.get('fullName', profile.get('name', '')),
                    profile.get('profileUrl', f"https://www.instagram.com/{username}/"),
                    profile.get('profilePictureUrl', profile.get('profilePicture', '')),
                    profile.get('instagramID', profile.get('id', '')),
                    profile.get('isVerified', False),
                    profile.get('postUrl', profile.get('sourcePostUrl', '')),
                    datetime.now(),
                    campaign_name
                ))
                
                result = cursor.fetchone()
                if result:
                    stats["new"] += 1
                else:
                    stats["existing"] += 1
                    
            except Exception as e:
                stats["errors"] += 1
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"✅ New leads: {stats['new']}")
        print(f"   Already existed: {stats['existing']}")
        if stats['errors']:
            print(f"   Errors: {stats['errors']}")
        
        return stats
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        return {"error": str(e)}


# ============================================================
# PART 4: Full Workflow
# ============================================================

def monitor_and_scrape(target_accounts: List[str]) -> Dict:
    """
    Full workflow:
    1. Check target accounts for new posts
    2. Send new posts to PhantomBuster
    
    Args:
        target_accounts: List of Instagram usernames to monitor
    
    Returns:
        Stats dict
    """
    print("\n" + "=" * 60)
    print("📱 INSTAGRAM POST MONITOR")
    print("=" * 60)
    
    stats = {
        "accounts_checked": 0,
        "new_posts_found": 0,
        "phantoms_launched": 0
    }
    
    for account in target_accounts:
        username = account.replace('@', '').strip()
        stats["accounts_checked"] += 1
        
        print(f"\n👤 Checking @{username}...")
        
        # Get latest posts via Playwright
        posts = get_latest_posts_playwright(username, max_posts=3)
        
        if not posts:
            print(f"   ⚠️ No posts found")
            continue
        
        # Get previously stored posts
        stored_urls = get_stored_posts(username)
        
        # Find new posts
        for post in posts:
            if post['url'] not in stored_urls:
                print(f"\n   🆕 NEW POST: {post['url']}")
                stats["new_posts_found"] += 1
                
                # Store the post
                if store_new_post(post):
                    print(f"      💾 Stored in database")
                
                # Launch PhantomBuster
                result = launch_phantom_for_post(post['url'])
                if result:
                    update_post_phantom_sent(post['url'])
                    stats["phantoms_launched"] += 1
                
                # Small delay between launches
                time.sleep(2)
            else:
                print(f"   ⏭️  Already tracked: {post['shortcode']}")
    
    print(f"\n{'=' * 60}")
    print(f"📊 MONITOR SUMMARY")
    print(f"   Accounts checked: {stats['accounts_checked']}")
    print(f"   New posts found: {stats['new_posts_found']}")
    print(f"   Phantoms launched: {stats['phantoms_launched']}")
    print(f"{'=' * 60}")
    
    return stats


def check_and_process_leads(campaign_name: str = "instagram_likers") -> Dict:
    """
    Check PhantomBuster for results and process leads.
    
    Returns:
        Stats dict
    """
    print("\n" + "=" * 60)
    print("🔍 PHANTOMBUSTER RESULT CHECKER")
    print("=" * 60)
    
    # Fetch results
    profiles = fetch_phantom_results()
    
    if not profiles:
        print("⚠️ No results to process")
        return {"leads_found": 0}
    
    # Store leads
    stats = store_leads_from_phantom(profiles, campaign_name)
    
    return {
        "leads_found": len(profiles),
        "new_leads": stats.get("new", 0),
        "existing_leads": stats.get("existing", 0)
    }


def get_uncontacted_leads(limit: int = 50) -> List[Dict]:
    """Get leads that haven't been contacted yet"""
    if not DATABASE_URL:
        return []
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT username, full_name, profile_url, campaign_name
            FROM instagram_leads
            WHERE contacted = FALSE
            ORDER BY created_at DESC
            LIMIT %s
        ''', (limit,))
        
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        leads = []
        for row in rows:
            leads.append({
                'username': row[0],
                'full_name': row[1],
                'profile_url': row[2],
                'campaign_name': row[3]
            })
        
        return leads
        
    except Exception as e:
        print(f"⚠️ DB error: {e}")
        return []


def main():
    parser = argparse.ArgumentParser(description='Instagram Lead Scraper Workflow')
    parser.add_argument('--monitor', type=str, nargs='*', 
                        help='Monitor accounts for new posts (e.g., @username)')
    parser.add_argument('--check-results', action='store_true',
                        help='Check PhantomBuster for new leads')
    parser.add_argument('--process-leads', action='store_true',
                        help='Show uncontacted leads ready for DM agent')
    parser.add_argument('--full-workflow', type=str, nargs='*',
                        help='Run full workflow for accounts')
    parser.add_argument('--campaign', type=str, default='instagram_likers',
                        help='Campaign name for tracking')
    
    args = parser.parse_args()
    
    print("🚀 Instagram Lead Scraper")
    print("=" * 60)
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"🔑 Phantom ID: {INSTAGRAM_LIKER_PHANTOM_ID}")
    
    if args.monitor:
        accounts = args.monitor if args.monitor else DEFAULT_TARGET_ACCOUNTS
        monitor_and_scrape(accounts)
    
    elif args.check_results:
        check_and_process_leads(args.campaign)
    
    elif args.process_leads:
        print("\n📋 UNCONTACTED LEADS:")
        leads = get_uncontacted_leads(limit=20)
        if leads:
            for i, lead in enumerate(leads, 1):
                print(f"   {i}. @{lead['username']} - {lead['full_name'] or 'N/A'}")
            print(f"\n   Total uncontacted: {len(leads)}")
            print(f"\n   Run DM agent: python implementation/instagram_dm_sales_agent.py")
        else:
            print("   No uncontacted leads found.")
    
    elif args.full_workflow:
        accounts = args.full_workflow if args.full_workflow else DEFAULT_TARGET_ACCOUNTS
        
        print("\n📍 STEP 1: Monitor for new posts")
        monitor_and_scrape(accounts)
        
        print("\n📍 STEP 2: Wait for PhantomBuster to process...")
        print("   (Results will be available in ~5-10 minutes)")
        
        print("\n📍 STEP 3: Check results later with:")
        print("   python implementation/instagram_lead_scraper.py --check-results")
    
    else:
        parser.print_help()
        print("\n📚 Examples:")
        print("   # Monitor an account for new posts")
        print("   python implementation/instagram_lead_scraper.py --monitor @kevbuildsapps")
        print()
        print("   # Check PhantomBuster for results")
        print("   python implementation/instagram_lead_scraper.py --check-results")
        print()
        print("   # Show uncontacted leads")
        print("   python implementation/instagram_lead_scraper.py --process-leads")
    
    print("\n✅ Done!")


if __name__ == "__main__":
    main()

