#!/usr/bin/env python3
"""
Instagram Post Likers Agent

Workflow triggered by form submission with Instagram post URLs.
Sends URLs to PhantomBuster Instagram Photo Likers agent to scrape all likers.

PhantomBuster API Key: Kpx3EFwIgklnBZhLuAz6aZniGulllO7zbwKk3ESdML0
Agent: Instagram Photo Likers

Usage:
    # Submit post URLs for scraping
    python3 implementation/instagram_post_likers_agent.py --submit "https://instagram.com/p/ABC123"
    
    # Submit multiple URLs
    python3 implementation/instagram_post_likers_agent.py --submit "url1" "url2" "url3"
    
    # Check scraping results
    python3 implementation/instagram_post_likers_agent.py --check-results
    
    # Process leads into database
    python3 implementation/instagram_post_likers_agent.py --process-leads
"""

import os
import json
import time
import requests
import psycopg2
from datetime import datetime
from dotenv import load_dotenv
import argparse
from typing import Optional, List, Dict

load_dotenv()

# PhantomBuster Configuration
PHANTOMBUSTER_API_KEY = os.getenv('PHANTOMBUSTER_LIKERS_API_KEY', 'u602bbVielKJIEGdTgYp9xkJBiDfWizvX3m0Ho1cwCY')
PHANTOMBUSTER_AGENT_ID = os.getenv('PHANTOMBUSTER_LIKERS_AGENT_ID', '4426839185658064')  # Instagram Photo Likers
API_BASE_URL = "https://api.phantombuster.com/api/v2"

DATABASE_URL = os.getenv('DATABASE_URL')


def get_phantombuster_headers():
    """Get headers for PhantomBuster API requests"""
    return {
        'X-Phantombuster-Key-1': PHANTOMBUSTER_API_KEY,
        'Content-Type': 'application/json'
    }


# ============================================================
# PART 1: Submit Post URLs to PhantomBuster
# ============================================================

def get_agent_info() -> Optional[Dict]:
    """Get current agent status and info"""
    url = f"{API_BASE_URL}/agents/fetch"
    params = {'id': PHANTOMBUSTER_AGENT_ID}
    headers = get_phantombuster_headers()
    
    try:
        response = requests.get(url, params=params, headers=headers)
        if response.status_code == 200:
            return response.json()
        else:
            print(f"❌ Failed to get agent info: {response.status_code}")
            return None
    except Exception as e:
        print(f"❌ Error: {e}")
        return None


def wait_for_agent_completion(max_wait: int = 120) -> bool:
    """
    Wait for the PhantomBuster agent to finish running.
    
    Args:
        max_wait: Maximum seconds to wait
    
    Returns:
        True if agent finished, False if timed out
    """
    url = f"{API_BASE_URL}/agents/fetch"
    params = {'id': PHANTOMBUSTER_AGENT_ID}
    headers = get_phantombuster_headers()
    
    start_time = time.time()
    while time.time() - start_time < max_wait:
        try:
            response = requests.get(url, params=params, headers=headers)
            if response.status_code == 200:
                data = response.json()
                # Check if agent is still running
                launch_status = data.get('lastEndStatus', '')
                is_running = data.get('runningContainers', 0) > 0
                
                if not is_running:
                    return True
                    
            print(f"      ⏳ Agent still running... waiting 10s")
            time.sleep(10)
            
        except Exception as e:
            print(f"      ⚠️ Status check error: {e}")
            time.sleep(10)
    
    return False


def launch_phantom_for_urls(post_urls: List[str], campaign_name: str = "photo_likers") -> Dict:
    """
    Launch PhantomBuster Instagram Photo Likers agent for each URL SEQUENTIALLY.
    Waits for each scrape to complete before moving to the next.
    
    Args:
        post_urls: List of Instagram post URLs to scrape likers from
        campaign_name: Campaign name for database tracking
    
    Returns:
        Dict with launch status and details
    """
    print(f"\n🚀 Launching PhantomBuster Photo Likers Agent (SEQUENTIAL MODE)")
    print(f"   📝 Posts to scrape: {len(post_urls)}")
    print(f"   ⏱️  Each post: ~30-60 seconds")
    print(f"   📊 Leads stored in DB after each scrape")
    
    url = f"{API_BASE_URL}/agents/launch"
    headers = get_phantombuster_headers()
    
    results = {
        "launched": 0,
        "failed": 0,
        "total_leads": 0,
        "container_ids": [],
        "errors": []
    }
    
    for i, post_url in enumerate(post_urls, 1):
        print(f"\n{'=' * 60}")
        print(f"📍 POST {i}/{len(post_urls)}")
        print(f"   🔗 {post_url}")
        
        # Clean the URL
        post_url = post_url.strip()
        if not post_url:
            continue
            
        # Ensure it's a valid Instagram post URL
        if 'instagram.com/p/' not in post_url and 'instagram.com/reel/' not in post_url:
            print(f"      ⚠️ Skipping - not a valid Instagram post URL")
            results["failed"] += 1
            results["errors"].append(f"Invalid URL: {post_url}")
            continue
        
        # STEP 1: Launch the scrape
        payload = {
            'id': PHANTOMBUSTER_AGENT_ID,
            'argument': {
                'spreadsheetUrl': post_url,
                'numberOfLikersPerPost': 1000,
                'sessionCookie': os.getenv('INSTAGRAM_SESSION_COOKIE', ''),
            }
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload)
            
            if response.status_code == 200:
                data = response.json()
                container_id = data.get('containerId', 'N/A')
                print(f"      ✅ Launched! Container: {container_id}")
                results["launched"] += 1
                results["container_ids"].append(container_id)
                
                # Store job in database
                store_submitted_post(post_url, container_id)
                
            else:
                error_msg = response.text[:100]
                print(f"      ❌ Failed: {response.status_code} - {error_msg}")
                results["failed"] += 1
                results["errors"].append(f"{post_url}: {error_msg}")
                continue
                
        except Exception as e:
            print(f"      ❌ Error: {e}")
            results["failed"] += 1
            results["errors"].append(f"{post_url}: {str(e)}")
            continue
        
        # STEP 2: Wait for scrape to complete (~30-60 seconds)
        print(f"      ⏳ Waiting for scrape to complete...")
        time.sleep(30)  # Initial wait
        
        if not wait_for_agent_completion(max_wait=90):
            print(f"      ⚠️ Scrape taking longer than expected, continuing anyway...")
        
        # STEP 3: Fetch results and store in DB
        print(f"      📥 Fetching results...")
        profiles = fetch_liker_results()
        
        if profiles:
            stats = process_leads_to_database(profiles, campaign_name)
            new_leads = stats.get('new', 0)
            results["total_leads"] += new_leads
            print(f"      💾 Stored {new_leads} new leads")
        else:
            print(f"      ⚠️ No results yet - leads may still be processing")
        
        # Small delay before next URL
        if i < len(post_urls):
            print(f"\n      ⏳ Waiting 5s before next post...")
            time.sleep(5)
    
    print(f"\n{'=' * 60}")
    print(f"📊 FINAL SUMMARY")
    print(f"   ✅ Posts scraped: {results['launched']}")
    print(f"   ❌ Failed: {results['failed']}")
    print(f"   👥 Total new leads: {results['total_leads']}")
    
    return results


def store_submitted_post(post_url: str, container_id: str):
    """Store submitted post in database for tracking"""
    if not DATABASE_URL:
        return
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        # Ensure table exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS instagram_liker_jobs (
                id SERIAL PRIMARY KEY,
                post_url TEXT NOT NULL,
                container_id TEXT,
                status TEXT DEFAULT 'pending',
                leads_count INTEGER DEFAULT 0,
                submitted_at TIMESTAMP DEFAULT NOW(),
                completed_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT NOW()
            );
            CREATE INDEX IF NOT EXISTS idx_liker_jobs_status 
                ON instagram_liker_jobs(status);
        ''')
        
        cursor.execute('''
            INSERT INTO instagram_liker_jobs (post_url, container_id, status)
            VALUES (%s, %s, %s)
        ''', (post_url, container_id, 'submitted'))
        
        conn.commit()
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"   ⚠️ DB error: {e}")


# ============================================================
# PART 2: Check Agent Results
# ============================================================

def check_agent_status() -> Dict:
    """Check the current status of the PhantomBuster agent"""
    url = f"{API_BASE_URL}/agents/fetch-output"
    params = {'id': PHANTOMBUSTER_AGENT_ID}
    headers = get_phantombuster_headers()
    
    print(f"\n🔍 Checking Agent Status")
    print(f"   Agent ID: {PHANTOMBUSTER_AGENT_ID}")
    
    try:
        response = requests.get(url, params=params, headers=headers)
        
        if response.status_code != 200:
            print(f"❌ API Error: {response.status_code}")
            return {"status": "error", "error": response.text}
        
        data = response.json()
        
        status = data.get('status', 'unknown')
        is_running = data.get('isAgentRunning', False)
        
        print(f"   ✅ Status: {status}")
        print(f"   🔄 Running: {is_running}")
        
        return {
            "status": status,
            "is_running": is_running,
            "output": data.get('output', '')[:500]
        }
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return {"status": "error", "error": str(e)}


def fetch_liker_results() -> Optional[List[Dict]]:
    """
    Fetch the scraped likers from PhantomBuster.
    
    Returns:
        List of liker profiles or None on failure
    """
    print(f"\n📥 Fetching Liker Results from PhantomBuster")
    print(f"   Agent ID: {PHANTOMBUSTER_AGENT_ID}")
    
    url = f"{API_BASE_URL}/agents/fetch-output"
    params = {'id': PHANTOMBUSTER_AGENT_ID}
    headers = get_phantombuster_headers()
    
    try:
        response = requests.get(url, params=params, headers=headers)
        
        if response.status_code != 200:
            print(f"❌ API Error: {response.status_code}")
            return None
        
        data = response.json()
        output = data.get('output', '')
        
        # Find result JSON URL in output
        result_json_url = None
        for line in output.split('\n'):
            if 'JSON saved at' in line and 'https://' in line:
                start = line.find('https://')
                end = line.find(' ', start) if line.find(' ', start) != -1 else len(line)
                result_json_url = line[start:end].strip()
                break
        
        # Fallback to S3 URL pattern
        if not result_json_url:
            agent_info = get_agent_info()
            if agent_info:
                org_folder = agent_info.get('orgS3Folder', '')
                s3_folder = agent_info.get('s3Folder', '')
                if org_folder and s3_folder:
                    result_json_url = f"https://phantombuster.s3.amazonaws.com/{org_folder}/{s3_folder}/result.json"
        
        if not result_json_url:
            print("❌ No result JSON URL found")
            print("   Agent might still be running or no results yet")
            return None
        
        print(f"   📄 Fetching: {result_json_url}")
        
        # Fetch the results
        json_response = requests.get(result_json_url)
        if json_response.status_code != 200:
            print(f"❌ Failed to fetch results: {json_response.status_code}")
            return None
        
        profiles = json_response.json()
        
        if isinstance(profiles, list):
            print(f"   ✅ Retrieved {len(profiles)} liker profiles")
            return profiles
        else:
            print(f"   ⚠️ Unexpected response format")
            return None
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return None


# ============================================================
# PART 3: Process & Store Leads
# ============================================================

def process_leads_to_database(profiles: List[Dict], campaign_name: str = "photo_likers") -> Dict:
    """
    Store scraped liker profiles as leads in the database.
    
    Args:
        profiles: List of liker profiles from PhantomBuster
        campaign_name: Campaign name for tracking
    
    Returns:
        Stats dict with counts
    """
    if not DATABASE_URL:
        print("❌ DATABASE_URL not set")
        return {"error": "No database connection"}
    
    if not profiles:
        print("⚠️ No profiles to process")
        return {"new": 0, "existing": 0}
    
    print(f"\n💾 Storing {len(profiles)} leads in database...")
    
    stats = {"new": 0, "existing": 0, "errors": 0}
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        # Ensure leads table exists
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
        
        for profile in profiles:
            username = profile.get('username', '').strip()
            if not username:
                username = profile.get('profileUrl', '').split('/')[-2] if profile.get('profileUrl') else ''
            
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
                    profile.get('postUrl', profile.get('sourceUrl', '')),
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
        
        print(f"   ✅ New leads: {stats['new']}")
        print(f"   📋 Already existed: {stats['existing']}")
        if stats['errors']:
            print(f"   ❌ Errors: {stats['errors']}")
        
        return stats
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        return {"error": str(e)}


def get_uncontacted_leads_count() -> int:
    """Get count of uncontacted leads"""
    if not DATABASE_URL:
        return 0
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM instagram_leads WHERE contacted = FALSE')
        count = cursor.fetchone()[0]
        
        cursor.close()
        conn.close()
        
        return count
        
    except Exception as e:
        return 0


# ============================================================
# PART 4: Form Submission Handler (for API/webhook)
# ============================================================

def handle_form_submission(post_urls: List[str], campaign_name: str = "photo_likers") -> Dict:
    """
    Handle form submission with Instagram post URLs.
    Processes URLs SEQUENTIALLY - scrapes, waits, stores leads, then moves to next.
    
    Args:
        post_urls: List of Instagram post URLs from form
        campaign_name: Campaign name for tracking in database
    
    Returns:
        Result dict with status and details
    """
    print("\n" + "=" * 60)
    print("📬 FORM SUBMISSION RECEIVED")
    print("=" * 60)
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📝 URLs submitted: {len(post_urls)}")
    print(f"📁 Campaign: {campaign_name}")
    
    # Validate URLs
    valid_urls = []
    for url in post_urls:
        url = url.strip()
        if url and ('instagram.com/p/' in url or 'instagram.com/reel/' in url):
            valid_urls.append(url)
        else:
            print(f"   ⚠️ Skipping invalid URL: {url}")
    
    if not valid_urls:
        return {
            "status": "error",
            "error": "No valid Instagram post URLs provided",
            "submitted": 0
        }
    
    # Launch PhantomBuster for each URL SEQUENTIALLY
    # Each URL: scrape → wait → store leads → next
    launch_result = launch_phantom_for_urls(valid_urls, campaign_name)
    
    return {
        "status": "success",
        "submitted": len(valid_urls),
        "launched": launch_result["launched"],
        "failed": launch_result["failed"],
        "total_leads": launch_result.get("total_leads", 0),
        "container_ids": launch_result["container_ids"],
        "message": f"Processed {launch_result['launched']} posts. {launch_result.get('total_leads', 0)} new leads stored."
    }


# ============================================================
# CLI Interface
# ============================================================

def main():
    parser = argparse.ArgumentParser(description='Instagram Post Likers Agent')
    parser.add_argument('--submit', nargs='+', 
                        help='Submit Instagram post URLs for scraping')
    parser.add_argument('--check-status', action='store_true',
                        help='Check PhantomBuster agent status')
    parser.add_argument('--check-results', action='store_true',
                        help='Check and fetch scraping results')
    parser.add_argument('--process-leads', action='store_true',
                        help='Process results and store as leads')
    parser.add_argument('--campaign', type=str, default='photo_likers',
                        help='Campaign name for tracking')
    
    args = parser.parse_args()
    
    print("🚀 Instagram Post Likers Agent")
    print("=" * 60)
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"🔑 API Key: {PHANTOMBUSTER_API_KEY[:10]}...")
    print(f"🤖 Agent ID: {PHANTOMBUSTER_AGENT_ID}")
    
    if args.submit:
        # Handle form submission
        result = handle_form_submission(args.submit)
        print(f"\n📊 Result: {json.dumps(result, indent=2)}")
    
    elif args.check_status:
        # Check agent status
        status = check_agent_status()
        print(f"\n📊 Status: {json.dumps(status, indent=2)}")
    
    elif args.check_results:
        # Fetch and display results
        profiles = fetch_liker_results()
        if profiles:
            print(f"\n📋 Sample Profiles (first 5):")
            for i, p in enumerate(profiles[:5], 1):
                username = p.get('username', 'N/A')
                full_name = p.get('fullName', p.get('name', 'N/A'))
                print(f"   {i}. @{username} - {full_name}")
    
    elif args.process_leads:
        # Fetch results and store as leads
        profiles = fetch_liker_results()
        if profiles:
            stats = process_leads_to_database(profiles, args.campaign)
            
            # Get total uncontacted
            uncontacted = get_uncontacted_leads_count()
            print(f"\n📬 Total uncontacted leads: {uncontacted}")
            print(f"\n🚀 Ready to run DM agent:")
            print(f"   python implementation/instagram_dm_sales_agent.py")
    
    else:
        parser.print_help()
        print("\n📚 Examples:")
        print("   # Submit a post URL for scraping")
        print('   python implementation/instagram_post_likers_agent.py --submit "https://instagram.com/p/ABC123"')
        print()
        print("   # Submit multiple URLs")
        print('   python implementation/instagram_post_likers_agent.py --submit "url1" "url2"')
        print()
        print("   # Check scraping results")
        print("   python implementation/instagram_post_likers_agent.py --check-results")
        print()
        print("   # Process leads into database")
        print("   python implementation/instagram_post_likers_agent.py --process-leads")
    
    print("\n✅ Done!")


if __name__ == "__main__":
    main()

