#!/usr/bin/env python3
"""
Debug Instantly API response structure
"""
import os
import requests
import json
from dotenv import load_dotenv

load_dotenv()

def debug_response():
    api_key = os.getenv('INSTANTLY_API_KEY')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    # Test analytics endpoint
    analytics_url = "https://api.instantly.ai/api/v2/accounts/analytics/daily"
    params = {
        'start_date': '2025-12-08',
        'end_date': '2025-12-08'
    }
    
    print("🔍 Debugging Instantly API response structure...")
    response = requests.get(analytics_url, params=params, headers=headers)
    
    print(f"Status Code: {response.status_code}")
    print(f"Raw Response:")
    print(json.dumps(response.json(), indent=2))
    
    # Analyze the structure
    data = response.json()
    print(f"\n📋 Response Analysis:")
    print(f"Response type: {type(data)}")
    if isinstance(data, dict):
        print(f"Top-level keys: {list(data.keys())}")
        for key, value in data.items():
            print(f"  {key}: {type(value)} - {value if not isinstance(value, (list, dict)) else f'{len(value)} items' if isinstance(value, list) else 'dict'}")
            if isinstance(value, list) and value:
                print(f"    First item type: {type(value[0])}")
                if isinstance(value[0], dict):
                    print(f"    First item keys: {list(value[0].keys())}")

if __name__ == "__main__":
    debug_response()