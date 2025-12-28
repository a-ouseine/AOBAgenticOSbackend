"""
Modal Cron Job: Instagram Lead Scraper

Two-phase workflow:
1. Every 6 hours: Check target accounts for new posts, send to PhantomBuster
2. Daily at 10 AM: Check PhantomBuster results for new leads

PhantomBuster Phantom ID: 6012275992389916 (Instagram Post Likers)

Deploy: modal deploy modal_instagram_lead_scraper.py
Test:   modal run modal_instagram_lead_scraper.py
"""

import modal
import json

app = modal.App("instagram-lead-scraper")

# Image with Playwright for browser automation
image = modal.Image.debian_slim(python_version="3.11").pip_install(
    "requests",
    "psycopg2-binary",
    "playwright",
).run_commands(
    "playwright install chromium",
    "playwright install-deps chromium",
)

# Configuration
INSTAGRAM_LIKER_PHANTOM_ID = "6012275992389916"
TARGET_ACCOUNTS = ["kevbuildsapps"]  # Accounts to monitor for new posts


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("agenticos-secrets")],
    schedule=modal.Cron("0 10 * * *"),  # Daily at 10 AM UTC (5 AM EST)
    timeout=600,
)
def check_phantom_results():
    """
    Daily job: Check PhantomBuster for new leads from post likers.
    """
    import os
    import requests
    import psycopg2
    from datetime import datetime

    print("🔍 Instagram Lead Scraper - PhantomBuster Result Checker")
    print("=" * 60)
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("⏰ Schedule: Daily at 10 AM UTC")
    print(f"🔑 Phantom ID: {INSTAGRAM_LIKER_PHANTOM_ID}")

    phantombuster_key = os.environ['PHANTOMBUSTER_API_KEY']
    database_url = os.environ['DATABASE_URL']
    
    headers = {
        'X-Phantombuster-Key-1': phantombuster_key,
        'Content-Type': 'application/json'
    }

    # Fetch results from PhantomBuster
    print("\n📥 Fetching results from PhantomBuster...")
    
    response = requests.get(
        'https://api.phantombuster.com/api/v2/agents/fetch-output',
        params={'id': INSTAGRAM_LIKER_PHANTOM_ID},
        headers=headers
    )

    if response.status_code != 200:
        print(f"❌ API Error: {response.status_code}")
        return {"status": "error", "error": response.text}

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

    # Fallback to S3 URL
    if not result_json_url:
        agent_info = requests.get(
            'https://api.phantombuster.com/api/v2/agents/fetch',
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
        return {"status": "error", "error": "No results"}

    print(f"📄 Fetching: {result_json_url}")

    # Fetch profiles
    json_response = requests.get(result_json_url)
    if json_response.status_code != 200:
        print(f"❌ Failed to fetch JSON: {json_response.status_code}")
        return {"status": "error", "error": "Failed to fetch results"}

    profiles = json_response.json()
    print(f"✅ Retrieved {len(profiles)} liker profiles")

    if not profiles:
        return {"status": "success", "new_leads": 0}

    # Store leads in database
    print("\n💾 Storing leads...")
    conn = psycopg2.connect(database_url)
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
        CREATE INDEX IF NOT EXISTS idx_instagram_leads_username ON instagram_leads(username);
        CREATE INDEX IF NOT EXISTS idx_instagram_leads_contacted ON instagram_leads(contacted);
    ''')
    conn.commit()

    new_count = 0
    existing_count = 0

    for profile in profiles:
        username = profile.get('username', '').strip().replace('@', '')
        if not username:
            continue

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
                profile.get('profilePictureUrl', ''),
                profile.get('instagramID', ''),
                profile.get('isVerified', False),
                profile.get('postUrl', ''),
                datetime.now(),
                'instagram_likers'
            ))

            result = cursor.fetchone()
            if result:
                new_count += 1
                print(f"   🆕 @{username}")
            else:
                existing_count += 1

        except Exception as e:
            print(f"   ⚠️ Error storing {username}: {e}")

    conn.commit()

    # Get total uncontacted leads
    cursor.execute('''
        SELECT COUNT(*) FROM instagram_leads WHERE contacted = FALSE
    ''')
    uncontacted = cursor.fetchone()[0]

    cursor.close()
    conn.close()

    print(f"\n{'=' * 60}")
    print(f"✅ RESULT CHECKER COMPLETE")
    print(f"   🆕 New leads: {new_count}")
    print(f"   📋 Already existed: {existing_count}")
    print(f"   📬 Total uncontacted: {uncontacted}")

    return {
        "status": "success",
        "profiles_found": len(profiles),
        "new_leads": new_count,
        "existing_leads": existing_count,
        "total_uncontacted": uncontacted
    }


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("agenticos-secrets")],
    timeout=900,  # 15 minutes for browser automation
)
def monitor_accounts_for_posts(accounts: list = None):
    """
    Check target accounts for new posts and send to PhantomBuster.
    Called manually or scheduled separately.
    """
    import os
    import requests
    import psycopg2
    from datetime import datetime
    import time

    print("📱 Instagram Post Monitor")
    print("=" * 60)
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    if accounts is None:
        accounts = TARGET_ACCOUNTS

    phantombuster_key = os.environ['PHANTOMBUSTER_API_KEY']
    database_url = os.environ['DATABASE_URL']

    pb_headers = {
        'X-Phantombuster-Key-1': phantombuster_key,
        'Content-Type': 'application/json'
    }

    # Import Playwright
    from playwright.sync_api import sync_playwright

    stats = {
        "accounts_checked": 0,
        "new_posts_found": 0,
        "phantoms_launched": 0
    }

    # Connect to database
    conn = psycopg2.connect(database_url)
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
        CREATE INDEX IF NOT EXISTS idx_monitored_posts_username ON instagram_monitored_posts(username);
    ''')
    conn.commit()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        )

        for account in accounts:
            username = account.replace('@', '').strip()
            stats["accounts_checked"] += 1

            print(f"\n👤 Checking @{username}...")

            try:
                page = context.new_page()
                page.goto(f"https://www.instagram.com/{username}/", wait_until='networkidle', timeout=30000)
                time.sleep(2)

                # Find post links
                post_links = page.query_selector_all('a[href*="/p/"]')

                posts = []
                seen_urls = set()
                for link in post_links[:6]:
                    href = link.get_attribute('href')
                    if href and '/p/' in href and href not in seen_urls:
                        seen_urls.add(href)
                        full_url = f"https://www.instagram.com{href}" if href.startswith('/') else href
                        shortcode = href.split('/p/')[1].split('/')[0]
                        posts.append({'url': full_url, 'shortcode': shortcode})

                        if len(posts) >= 3:
                            break

                page.close()

                print(f"   📸 Found {len(posts)} posts")

                # Get stored posts
                cursor.execute(
                    'SELECT post_url FROM instagram_monitored_posts WHERE username = %s',
                    (username,)
                )
                stored_urls = [row[0] for row in cursor.fetchall()]

                # Process new posts
                for post in posts:
                    if post['url'] not in stored_urls:
                        print(f"   🆕 NEW: {post['url']}")
                        stats["new_posts_found"] += 1

                        # Store post
                        cursor.execute('''
                            INSERT INTO instagram_monitored_posts (username, post_url, shortcode)
                            VALUES (%s, %s, %s)
                            ON CONFLICT (post_url) DO NOTHING
                        ''', (username, post['url'], post['shortcode']))
                        conn.commit()

                        # Launch PhantomBuster
                        print(f"   🚀 Launching PhantomBuster...")
                        launch_response = requests.post(
                            'https://api.phantombuster.com/api/v2/agents/launch',
                            headers=pb_headers,
                            json={
                                'id': INSTAGRAM_LIKER_PHANTOM_ID,
                                'argument': {
                                    'spreadsheetUrl': post['url'],
                                    'numberOfLikersPerPost': 1000,
                                }
                            }
                        )

                        if launch_response.status_code == 200:
                            print(f"   ✅ Phantom launched!")
                            cursor.execute('''
                                UPDATE instagram_monitored_posts 
                                SET phantom_sent = TRUE, phantom_sent_at = NOW()
                                WHERE post_url = %s
                            ''', (post['url'],))
                            conn.commit()
                            stats["phantoms_launched"] += 1
                        else:
                            print(f"   ❌ Launch failed: {launch_response.status_code}")

                        time.sleep(3)  # Delay between launches

            except Exception as e:
                print(f"   ❌ Error: {e}")

        browser.close()

    cursor.close()
    conn.close()

    print(f"\n{'=' * 60}")
    print(f"✅ MONITOR COMPLETE")
    print(f"   👤 Accounts checked: {stats['accounts_checked']}")
    print(f"   📸 New posts found: {stats['new_posts_found']}")
    print(f"   🚀 Phantoms launched: {stats['phantoms_launched']}")

    return stats


@app.local_entrypoint()
def main():
    """Manual test - run both functions"""
    print("🚀 Instagram Lead Scraper - Manual Run")
    print("=" * 60)
    
    # First check for new posts
    print("\n📍 STEP 1: Checking for new posts...")
    monitor_result = monitor_accounts_for_posts.remote(TARGET_ACCOUNTS)
    print(f"Monitor result: {monitor_result}")
    
    # Then check PhantomBuster results
    print("\n📍 STEP 2: Checking PhantomBuster results...")
    check_result = check_phantom_results.remote()
    print(f"Check result: {check_result}")
    
    print("\n🎉 Complete!")

