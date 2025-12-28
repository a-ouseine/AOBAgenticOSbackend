#!/usr/bin/env python3
"""
Test Instantly API access and response format
"""
import os
import requests
from dotenv import load_dotenv

load_dotenv()

def test_api():
    api_key = os.getenv('INSTANTLY_API_KEY')
    print(f"🔑 Using API Key: {api_key[:20]}...")
    
    # Test basic authentication first
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    # Try getting campaigns first (simpler endpoint)
    print("🧪 Testing campaigns endpoint...")
    response = requests.get('https://api.instantly.ai/api/v2/campaigns', headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text[:500]}...")
    
    if response.status_code == 200:
        print("\n✅ API key works! Now testing analytics endpoint...")
        
        # Test analytics endpoint
        analytics_url = "https://api.instantly.ai/api/v2/accounts/analytics/daily"
        params = {
            'start_date': '2025-12-09',
            'end_date': '2025-12-09'
        }
        
        response = requests.get(analytics_url, params=params, headers=headers)
        print(f"Analytics Status: {response.status_code}")
        print(f"Analytics Response: {response.text}")
    
if __name__ == "__main__":
    test_api()