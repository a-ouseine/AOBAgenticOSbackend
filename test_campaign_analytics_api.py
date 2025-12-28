#!/usr/bin/env python3
"""
Test Campaign Analytics Overview API to understand schema
"""
import os
import requests
import json
from dotenv import load_dotenv

load_dotenv()

def test_campaign_analytics_api():
    api_key = os.getenv('INSTANTLY_API_KEY')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    # First, let's get available campaigns to use as reference
    print("🔍 Getting available campaigns...")
    campaigns_response = requests.get('https://api.instantly.ai/api/v2/campaigns', headers=headers)
    
    if campaigns_response.status_code == 200:
        campaigns_data = campaigns_response.json()
        
        # Handle different response structures
        if isinstance(campaigns_data, dict) and 'items' in campaigns_data:
            campaigns = campaigns_data['items']
        elif isinstance(campaigns_data, list):
            campaigns = campaigns_data
        else:
            campaigns = campaigns_data
            
        print(f"✅ Found campaigns")
        print(f"Raw campaigns response: {json.dumps(campaigns_data, indent=2)[:500]}...")
        
        if campaigns and isinstance(campaigns, list):
            print(f"\n📋 Available campaigns ({len(campaigns)} total):")
            for i, campaign in enumerate(campaigns[:3]):
                campaign_id = campaign.get('id', 'unknown')
                campaign_name = campaign.get('name', 'unnamed')
                status = campaign.get('status', 'unknown')
                print(f"  {i+1}. {campaign_name} (ID: {campaign_id}, Status: {status})")
            
            # Test campaign analytics overview API
            print(f"\n🧪 Testing Campaign Analytics Overview API...")
            
            # Try different parameter combinations
            test_scenarios = [
                # Test 1: No parameters
                {},
                # Test 2: With date range
                {
                    'start_date': '2025-12-08',
                    'end_date': '2025-12-09'
                },
                # Test 3: With specific campaign ID (if available)
                {
                    'campaign_id': campaigns[0].get('id') if campaigns else None,
                    'start_date': '2025-12-08',
                    'end_date': '2025-12-09'
                } if campaigns else {}
            ]
            
            for i, params in enumerate(test_scenarios, 1):
                if not params and i == 3:  # Skip empty scenario 3 if no campaigns
                    continue
                    
                print(f"\n--- Test Scenario {i} ---")
                print(f"Parameters: {params}")
                
                # Try both GET and POST methods
                for method in ['GET', 'POST']:
                    print(f"\n🔄 Trying {method} method...")
                    
                    try:
                        if method == 'GET':
                            response = requests.get(
                                'https://api.instantly.ai/api/v2/analytics/getcampaignanalyticsoverview',
                                params=params,
                                headers=headers,
                                timeout=10
                            )
                        else:  # POST
                            response = requests.post(
                                'https://api.instantly.ai/api/v2/analytics/getcampaignanalyticsoverview',
                                json=params,
                                headers=headers,
                                timeout=10
                            )
                        
                        print(f"Status Code: {response.status_code}")
                        
                        if response.status_code == 200:
                            data = response.json()
                            print(f"✅ Success! Response type: {type(data)}")
                            print("Raw Response (first 1000 chars):")
                            response_text = json.dumps(data, indent=2)
                            print(response_text[:1000] + ("..." if len(response_text) > 1000 else ""))
                            
                            # Analyze structure
                            analyze_response_structure(data)
                            return  # Stop on first success
                        else:
                            print(f"❌ Error: {response.text}")
                            
                    except requests.RequestException as e:
                        print(f"❌ Request failed: {e}")
                    except Exception as e:
                        print(f"❌ Unexpected error: {e}")
        else:
            print("❌ No campaigns found to test with")
    else:
        print(f"❌ Failed to get campaigns: {campaigns_response.status_code} - {campaigns_response.text}")

def analyze_response_structure(data):
    """Analyze the response structure to understand the schema"""
    print(f"\n📊 Response Structure Analysis:")
    print(f"Root type: {type(data)}")
    
    if isinstance(data, dict):
        print(f"Root keys: {list(data.keys())}")
        for key, value in data.items():
            print(f"  {key}: {type(value)}")
            if isinstance(value, list) and value:
                print(f"    List with {len(value)} items")
                if isinstance(value[0], dict):
                    print(f"    First item keys: {list(value[0].keys())}")
            elif isinstance(value, dict):
                print(f"    Dict keys: {list(value.keys())}")
    elif isinstance(data, list):
        print(f"List with {len(data)} items")
        if data and isinstance(data[0], dict):
            print(f"First item keys: {list(data[0].keys())}")

if __name__ == "__main__":
    test_campaign_analytics_api()