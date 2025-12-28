"""
Modal API: Instagram Post Likers Workflow

Web endpoint that receives Instagram post URLs via form submission
and triggers PhantomBuster to scrape likers.

PhantomBuster API Key: Kpx3EFwIgklnBZhLuAz6aZniGulllO7zbwKk3ESdML0
Agent ID: 6012275992389916 (Instagram Photo Likers)

Endpoints:
    POST /submit - Submit post URLs for scraping
    GET /status - Check agent status  
    GET /results - Fetch latest results
    POST /process - Process results into leads database

Deploy: modal deploy modal_instagram_likers_api.py
Test:   modal run modal_instagram_likers_api.py

Usage:
    curl -X POST https://<your-modal-url>/submit \\
         -H "Content-Type: application/json" \\
         -d '{"urls": ["https://instagram.com/p/ABC123", "https://instagram.com/p/XYZ789"]}'
"""

import modal
import json

app = modal.App("instagram-likers-api")

image = modal.Image.debian_slim(python_version="3.11").pip_install(
    "requests",
    "psycopg2-binary",
    "fastapi",
)

# PhantomBuster Configuration
PHANTOMBUSTER_API_KEY = "Kpx3EFwIgklnBZhLuAz6aZniGulllO7zbwKk3ESdML0"
PHANTOMBUSTER_AGENT_ID = "7648292165721752"
API_BASE_URL = "https://api.phantombuster.com/api/v2"


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("agenticos-secrets")],
)
@modal.fastapi_endpoint(method="POST")
def submit_urls(data: dict):
    """
    Submit Instagram post URLs for scraping.
    
    Request body:
        {
            "urls": ["https://instagram.com/p/ABC123", "https://instagram.com/p/XYZ789"]
        }
    
    Response:
        {
            "status": "success",
            "submitted": 2,
            "launched": 2,
            "message": "..."
        }
    """
    import os
    import time
    import requests
    import psycopg2
    from datetime import datetime
    
    print("📬 Form Submission Received")
    print("=" * 60)
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Get URLs from request
    post_urls = data.get('urls', [])
    
    if not post_urls:
        return {
            "status": "error",
            "error": "No URLs provided. Send {'urls': ['url1', 'url2']}"
        }
    
    print(f"📝 URLs received: {len(post_urls)}")
    
    # Validate URLs
    valid_urls = []
    for url in post_urls:
        url = str(url).strip()
        if url and ('instagram.com/p/' in url or 'instagram.com/reel/' in url):
            valid_urls.append(url)
        else:
            print(f"   ⚠️ Invalid: {url}")
    
    if not valid_urls:
        return {
            "status": "error",
            "error": "No valid Instagram post URLs. URLs must contain instagram.com/p/ or instagram.com/reel/"
        }
    
    # PhantomBuster headers
    headers = {
        'X-Phantombuster-Key-1': PHANTOMBUSTER_API_KEY,
        'Content-Type': 'application/json'
    }
    
    # Database connection
    database_url = os.environ.get('DATABASE_URL')
    conn = None
    cursor = None
    
    if database_url:
        try:
            conn = psycopg2.connect(database_url)
            cursor = conn.cursor()
            
            # Ensure tracking table exists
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
            ''')
            conn.commit()
        except Exception as e:
            print(f"⚠️ DB connection error: {e}")
    
    # Launch PhantomBuster for each URL
    results = {
        "launched": 0,
        "failed": 0,
        "container_ids": [],
        "errors": []
    }
    
    for url in valid_urls:
        print(f"\n🚀 Launching for: {url}")
        
        payload = {
            'id': PHANTOMBUSTER_AGENT_ID,
            'argument': {
                'spreadsheetUrl': url,
                'numberOfLikersPerPost': 1000,
            }
        }
        
        try:
            response = requests.post(
                f"{API_BASE_URL}/agents/launch",
                headers=headers,
                json=payload
            )
            
            if response.status_code == 200:
                data = response.json()
                container_id = data.get('containerId', 'N/A')
                print(f"   ✅ Launched! Container: {container_id}")
                results["launched"] += 1
                results["container_ids"].append(container_id)
                
                # Store in database
                if cursor:
                    cursor.execute('''
                        INSERT INTO instagram_liker_jobs (post_url, container_id, status)
                        VALUES (%s, %s, %s)
                    ''', (url, container_id, 'submitted'))
                    conn.commit()
            else:
                error = response.text[:100]
                print(f"   ❌ Failed: {error}")
                results["failed"] += 1
                results["errors"].append(f"{url}: {error}")
                
        except Exception as e:
            print(f"   ❌ Error: {e}")
            results["failed"] += 1
            results["errors"].append(f"{url}: {str(e)}")
        
        # Rate limit protection
        if len(valid_urls) > 1:
            time.sleep(2)
    
    if cursor:
        cursor.close()
    if conn:
        conn.close()
    
    return {
        "status": "success",
        "submitted": len(valid_urls),
        "launched": results["launched"],
        "failed": results["failed"],
        "container_ids": results["container_ids"],
        "errors": results["errors"] if results["errors"] else None,
        "message": f"Submitted {results['launched']} posts for scraping. Results available in ~5-10 minutes."
    }


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("agenticos-secrets")],
)
@modal.fastapi_endpoint(method="GET")
def check_status():
    """Check the current status of the PhantomBuster agent"""
    import requests
    from datetime import datetime
    
    print("🔍 Checking Agent Status")
    
    headers = {
        'X-Phantombuster-Key-1': PHANTOMBUSTER_API_KEY,
        'Content-Type': 'application/json'
    }
    
    try:
        response = requests.get(
            f"{API_BASE_URL}/agents/fetch-output",
            params={'id': PHANTOMBUSTER_AGENT_ID},
            headers=headers
        )
        
        if response.status_code == 200:
            data = response.json()
            return {
                "status": "success",
                "agent_status": data.get('status', 'unknown'),
                "is_running": data.get('isAgentRunning', False),
                "last_run": data.get('lastEndAt', 'N/A'),
                "checked_at": datetime.now().isoformat()
            }
        else:
            return {
                "status": "error",
                "error": f"API returned {response.status_code}"
            }
            
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("agenticos-secrets")],
)
@modal.fastapi_endpoint(method="GET")
def get_results():
    """Fetch the latest scraping results from PhantomBuster"""
    import requests
    from datetime import datetime
    
    print("📥 Fetching Results")
    
    headers = {
        'X-Phantombuster-Key-1': PHANTOMBUSTER_API_KEY,
        'Content-Type': 'application/json'
    }
    
    try:
        # Get output info
        response = requests.get(
            f"{API_BASE_URL}/agents/fetch-output",
            params={'id': PHANTOMBUSTER_AGENT_ID},
            headers=headers
        )
        
        if response.status_code != 200:
            return {"status": "error", "error": "Failed to fetch output"}
        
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
            agent_response = requests.get(
                f"{API_BASE_URL}/agents/fetch",
                params={'id': PHANTOMBUSTER_AGENT_ID},
                headers=headers
            )
            if agent_response.status_code == 200:
                agent_data = agent_response.json()
                org_folder = agent_data.get('orgS3Folder', '')
                s3_folder = agent_data.get('s3Folder', '')
                if org_folder and s3_folder:
                    result_json_url = f"https://phantombuster.s3.amazonaws.com/{org_folder}/{s3_folder}/result.json"
        
        if not result_json_url:
            return {
                "status": "pending",
                "message": "No results yet. Agent might still be running."
            }
        
        # Fetch profiles
        json_response = requests.get(result_json_url)
        if json_response.status_code != 200:
            return {"status": "error", "error": "Failed to fetch result JSON"}
        
        profiles = json_response.json()
        
        # Return summary + sample
        sample = []
        for p in profiles[:10]:
            sample.append({
                "username": p.get('username', 'N/A'),
                "fullName": p.get('fullName', p.get('name', 'N/A')),
                "profileUrl": p.get('profileUrl', '')
            })
        
        return {
            "status": "success",
            "total_profiles": len(profiles),
            "sample": sample,
            "result_url": result_json_url,
            "fetched_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("agenticos-secrets")],
)
@modal.fastapi_endpoint(method="POST")
def process_leads(data: dict = None):
    """
    Fetch results from PhantomBuster and store as leads in database.
    
    Request body (optional):
        {"campaign": "my_campaign_name"}
    """
    import os
    import requests
    import psycopg2
    from datetime import datetime
    
    print("💾 Processing Leads")
    
    campaign = "photo_likers"
    if data:
        campaign = data.get('campaign', campaign)
    
    database_url = os.environ.get('DATABASE_URL')
    if not database_url:
        return {"status": "error", "error": "DATABASE_URL not configured"}
    
    headers = {
        'X-Phantombuster-Key-1': PHANTOMBUSTER_API_KEY,
        'Content-Type': 'application/json'
    }
    
    # Fetch results (same as get_results)
    try:
        response = requests.get(
            f"{API_BASE_URL}/agents/fetch-output",
            params={'id': PHANTOMBUSTER_AGENT_ID},
            headers=headers
        )
        
        data = response.json()
        output = data.get('output', '')
        
        # Find result URL
        result_json_url = None
        for line in output.split('\n'):
            if 'JSON saved at' in line and 'https://' in line:
                start = line.find('https://')
                end = line.find(' ', start) if line.find(' ', start) != -1 else len(line)
                result_json_url = line[start:end].strip()
                break
        
        if not result_json_url:
            agent_response = requests.get(
                f"{API_BASE_URL}/agents/fetch",
                params={'id': PHANTOMBUSTER_AGENT_ID},
                headers=headers
            )
            if agent_response.status_code == 200:
                agent_data = agent_response.json()
                org_folder = agent_data.get('orgS3Folder', '')
                s3_folder = agent_data.get('s3Folder', '')
                if org_folder and s3_folder:
                    result_json_url = f"https://phantombuster.s3.amazonaws.com/{org_folder}/{s3_folder}/result.json"
        
        if not result_json_url:
            return {"status": "pending", "message": "No results available yet"}
        
        json_response = requests.get(result_json_url)
        profiles = json_response.json()
        
    except Exception as e:
        return {"status": "error", "error": f"Failed to fetch results: {e}"}
    
    # Store in database
    try:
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
                        instagram_id, is_verified, source_photo_url, scraped_at, campaign_name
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
                    campaign
                ))
                
                if cursor.fetchone():
                    new_count += 1
                else:
                    existing_count += 1
                    
            except:
                pass
        
        conn.commit()
        
        # Get total uncontacted
        cursor.execute('SELECT COUNT(*) FROM instagram_leads WHERE contacted = FALSE')
        uncontacted = cursor.fetchone()[0]
        
        cursor.close()
        conn.close()
        
        return {
            "status": "success",
            "profiles_found": len(profiles),
            "new_leads": new_count,
            "existing_leads": existing_count,
            "total_uncontacted": uncontacted,
            "campaign": campaign,
            "next_step": "Run DM agent: python implementation/instagram_dm_sales_agent.py"
        }
        
    except Exception as e:
        return {"status": "error", "error": f"Database error: {e}"}


@app.local_entrypoint()
def main():
    """Test the API locally"""
    print("🚀 Instagram Likers API - Local Test")
    print("=" * 60)
    
    # Test with a sample URL
    test_urls = ["https://www.instagram.com/p/test123/"]
    
    print("\n📋 Testing submit endpoint...")
    result = submit_urls.remote({"urls": test_urls})
    print(f"Result: {json.dumps(result, indent=2)}")
    
    print("\n📋 Testing status endpoint...")
    status = check_status.remote()
    print(f"Status: {json.dumps(status, indent=2)}")
    
    print("\n🎉 API Test Complete!")
    print("\nEndpoints will be available at:")
    print("   POST /submit - Submit URLs")
    print("   GET /status - Check agent status")
    print("   GET /results - Fetch results")
    print("   POST /process - Store leads in DB")

