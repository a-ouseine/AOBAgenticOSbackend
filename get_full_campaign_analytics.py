#!/usr/bin/env python3
"""
Get full campaign analytics response to understand the complete schema
"""
import os
import requests
import json
from dotenv import load_dotenv

load_dotenv()

def get_full_campaign_analytics():
    api_key = os.getenv('INSTANTLY_API_KEY')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    # Correct endpoint found
    endpoint = 'https://api.instantly.ai/api/v2/campaigns/analytics/overview'
    
    params = {
        'start_date': '2025-12-08',
        'end_date': '2025-12-09'
    }
    
    print("🔍 Getting full campaign analytics overview...")
    print(f"Endpoint: {endpoint}")
    print(f"Parameters: {params}")
    
    try:
        response = requests.get(endpoint, params=params, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Success! Full response:")
            print(json.dumps(data, indent=2))
            
            # Analyze all fields
            print(f"\n📊 Schema Analysis:")
            print(f"Total fields: {len(data)}")
            
            for key, value in data.items():
                value_type = type(value).__name__
                print(f"  {key:<35} : {value_type:<10} = {value}")
            
            return data
        else:
            print(f"❌ Error {response.status_code}: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Request failed: {e}")
        return None

if __name__ == "__main__":
    get_full_campaign_analytics()