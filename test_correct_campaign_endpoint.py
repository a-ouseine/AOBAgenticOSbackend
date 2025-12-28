#!/usr/bin/env python3
"""
Test different Campaign Analytics endpoint variations to find the correct one
"""
import os
import requests
import json
from dotenv import load_dotenv

load_dotenv()

def test_endpoint_variations():
    api_key = os.getenv('INSTANTLY_API_KEY')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    # Different endpoint variations to test
    endpoint_variations = [
        'https://api.instantly.ai/api/v2/analytics/getcampaignanalyticsoverview',
        'https://api.instantly.ai/api/v2/analytics/campaign-analytics-overview',
        'https://api.instantly.ai/api/v2/analytics/campaign/overview',
        'https://api.instantly.ai/api/v2/campaign/analytics/overview',
        'https://api.instantly.ai/api/v2/campaigns/analytics/overview',
        'https://api.instantly.ai/api/v2/analytics/campaign-overview',
        'https://api.instantly.ai/api/v2/analytics/campaigns/overview',
        'https://api.instantly.ai/api/v2/analytics/overview',
        # Alternative with underscores/dashes
        'https://api.instantly.ai/api/v2/analytics/get_campaign_analytics_overview',
        'https://api.instantly.ai/api/v2/analytics/get-campaign-analytics-overview'
    ]
    
    params = {
        'start_date': '2025-12-08',
        'end_date': '2025-12-09'
    }
    
    print("🔍 Testing different endpoint variations...")
    
    for i, endpoint in enumerate(endpoint_variations, 1):
        print(f"\n--- Test {i}: {endpoint.split('/')[-1]} ---")
        
        try:
            # Try GET first
            response = requests.get(endpoint, params=params, headers=headers, timeout=5)
            
            if response.status_code == 200:
                print(f"✅ SUCCESS! Found working endpoint: {endpoint}")
                data = response.json()
                print(f"Response preview: {json.dumps(data, indent=2)[:500]}...")
                return endpoint, data
            elif response.status_code == 404:
                print(f"❌ 404 - Endpoint not found")
            elif response.status_code == 400:
                print(f"⚠️ 400 - Bad Request (endpoint might exist but need different params)")
                print(f"Error: {response.text}")
            elif response.status_code == 401:
                print(f"🔑 401 - Unauthorized (endpoint exists but auth issue)")
            elif response.status_code == 405:
                print(f"🔄 405 - Method not allowed, trying POST...")
                # Try POST if GET is not allowed
                post_response = requests.post(endpoint, json=params, headers=headers, timeout=5)
                if post_response.status_code == 200:
                    print(f"✅ SUCCESS with POST! Found working endpoint: {endpoint}")
                    data = post_response.json()
                    print(f"Response preview: {json.dumps(data, indent=2)[:500]}...")
                    return endpoint, data
                else:
                    print(f"❌ POST also failed: {post_response.status_code}")
            else:
                print(f"❓ {response.status_code} - {response.text[:100]}")
                
        except requests.RequestException as e:
            print(f"❌ Request failed: {e}")
    
    # If no endpoints work, let's check what analytics endpoints are available
    print(f"\n🔍 Let's see what analytics endpoints are available...")
    base_analytics_url = "https://api.instantly.ai/api/v2/analytics"
    
    try:
        response = requests.get(base_analytics_url, headers=headers, timeout=5)
        print(f"Base analytics endpoint status: {response.status_code}")
        if response.status_code != 404:
            print(f"Response: {response.text[:300]}...")
    except Exception as e:
        print(f"Failed to test base endpoint: {e}")
    
    return None, None

if __name__ == "__main__":
    endpoint, data = test_endpoint_variations()
    if not endpoint:
        print("\n❌ No working endpoint found. The API endpoint might be different than documented.")
        print("💡 Suggestion: Check the official Instantly.ai API documentation for the correct endpoint.")