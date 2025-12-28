#!/usr/bin/env python3
"""
Instagram Lead Processor - Personalized DM Generator

Reads raw Instagram lead data and generates personalized cold DMs
using an Alex Hormozi-style "Instantly for Instagram" pitch.

Now with Neon database integration:
- Stores all leads in instagram_leads table
- Tracks contacted status
- Prevents duplicate imports

Usage:
    python implementation/instagram_lead_processor.py --input /path/to/leads.csv
    python implementation/instagram_lead_processor.py --input /path/to/leads.csv --campaign "Campaign Name"
    python implementation/instagram_lead_processor.py --input /path/to/leads.csv --preview 5
"""

import csv
import os
import argparse
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

# ============================================================
# MESSAGE TEMPLATES - Alex Hormozi Style
# ============================================================

HORMOZI_TEMPLATE = """{{fullName}} –

We built Instantly for Instagram.

→ Automated DMs at scale
→ Personalized using AI
→ Books calls while you sleep

Works for @{{username}} out of the box.

Reply "demo" if you want to see it."""

TEMPLATE_SHORT = """{{fullName}} –

Built Instantly for Instagram.

Automated DMs. Personalized. Scales infinitely.

Want to see it?"""

TEMPLATE_PROBLEM_SOLUTION = """{{fullName}} –

You're probably spending hours in DMs trying to grow @{{username}}.

We automated the entire thing.

Personalized outreach. Auto-replies. Booked calls.

It's like Instantly.ai but for Instagram.

Want access?"""

TEMPLATE_BOLD_CLAIM = """{{fullName}} –

We send 1,000+ personalized Instagram DMs per day.

Zero manual work.

Built the infrastructure ourselves – calling it "Instantly for IG."

If you want in, reply "show me"."""

TEMPLATES = {
    "default": HORMOZI_TEMPLATE,
    "short": TEMPLATE_SHORT,
    "problem": TEMPLATE_PROBLEM_SOLUTION,
    "bold": TEMPLATE_BOLD_CLAIM,
}


def get_db_connection():
    """Get database connection"""
    if not DATABASE_URL:
        return None
    try:
        import psycopg2
        return psycopg2.connect(DATABASE_URL)
    except Exception as e:
        print(f"⚠️ Database connection failed: {e}")
        return None


def clean_username(username: str) -> str:
    """Clean username - remove @ and whitespace"""
    if not username:
        return ""
    return username.strip().replace("@", "").strip()


def clean_fullname(fullname: str, username: str) -> str:
    """Clean and fallback for fullName."""
    if not fullname or not fullname.strip():
        return "Hey there"
    
    fullname = fullname.strip()
    
    if fullname.lower() == username.lower():
        return "Hey there"
    
    if len(fullname) < 2:
        return "Hey there"
    
    return fullname


def personalize_message(template: str, username: str, fullname: str) -> str:
    """Replace template variables with actual values."""
    message = template
    username = clean_username(username)
    fullname = clean_fullname(fullname, username)
    
    message = message.replace("{{fullName}}", fullname)
    message = message.replace("{{username}}", username)
    
    return message.strip()


def store_leads_in_db(leads: List[Dict], campaign_name: str, template_name: str) -> dict:
    """
    Store leads in the instagram_leads database table.
    Uses upsert to avoid duplicates.
    """
    conn = get_db_connection()
    if not conn:
        return {"stored": 0, "skipped": 0, "error": "No database connection"}
    
    stats = {"stored": 0, "updated": 0, "skipped": 0}
    
    try:
        cursor = conn.cursor()
        
        for lead in leads:
            try:
                # Upsert - insert or update on conflict
                cursor.execute("""
                    INSERT INTO instagram_leads (
                        username, full_name, profile_url, profile_picture_url,
                        instagram_id, is_verified, source_photo_url, scraped_at,
                        campaign_name, template_used, message_sent
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (username) DO UPDATE SET
                        full_name = COALESCE(EXCLUDED.full_name, instagram_leads.full_name),
                        profile_url = COALESCE(EXCLUDED.profile_url, instagram_leads.profile_url),
                        profile_picture_url = COALESCE(EXCLUDED.profile_picture_url, instagram_leads.profile_picture_url),
                        instagram_id = COALESCE(EXCLUDED.instagram_id, instagram_leads.instagram_id),
                        campaign_name = EXCLUDED.campaign_name,
                        template_used = EXCLUDED.template_used,
                        message_sent = EXCLUDED.message_sent,
                        updated_at = NOW()
                    RETURNING (xmax = 0) AS inserted
                """, (
                    lead.get("username"),
                    lead.get("full_name"),
                    lead.get("profile_url"),
                    lead.get("profile_picture_url"),
                    lead.get("instagram_id"),
                    lead.get("is_verified", False),
                    lead.get("source_photo_url"),
                    lead.get("scraped_at"),
                    campaign_name,
                    template_name,
                    lead.get("message"),
                ))
                
                result = cursor.fetchone()
                if result and result[0]:
                    stats["stored"] += 1
                else:
                    stats["updated"] += 1
                    
            except Exception as e:
                stats["skipped"] += 1
                print(f"⚠️ Error storing {lead.get('username')}: {e}")
        
        conn.commit()
        cursor.close()
        conn.close()
        
    except Exception as e:
        stats["error"] = str(e)
        print(f"❌ Database error: {e}")
    
    return stats


def process_leads(
    input_file: str,
    output_file: str,
    template_name: str = "default",
    campaign_name: str = "default",
    preview_count: Optional[int] = None,
    store_db: bool = True
) -> dict:
    """
    Process raw Instagram leads and generate personalized messages.
    Stores all leads in the database with full metadata.
    """
    input_path = Path(input_file)
    output_path = Path(output_file)
    
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")
    
    template = TEMPLATES.get(template_name, HORMOZI_TEMPLATE)
    
    stats = {
        "total": 0,
        "processed": 0,
        "skipped_no_username": 0,
        "output_file": str(output_path),
        "db_stored": 0,
        "db_updated": 0,
    }
    
    leads = []
    leads_for_db = []
    
    # Read input CSV
    with open(input_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        
        for row in reader:
            stats["total"] += 1
            
            username = row.get("username", "").strip()
            if not username:
                stats["skipped_no_username"] += 1
                continue
            
            username = clean_username(username)
            fullname = row.get("fullName", "")
            
            # Generate personalized message
            message = personalize_message(template, username, fullname)
            
            # Parse timestamp
            scraped_at = None
            if row.get("timestamp"):
                try:
                    scraped_at = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
                except:
                    pass
            
            # For CSV output
            leads.append({
                "username": username,
                "message": message,
                "fullName": clean_fullname(fullname, username),
            })
            
            # For database storage (full data)
            leads_for_db.append({
                "username": username,
                "full_name": row.get("fullName", "").strip() or None,
                "profile_url": row.get("profileUrl", "").strip() or None,
                "profile_picture_url": row.get("profilePictureUrl", "").strip() or None,
                "instagram_id": row.get("instagramID", "").strip() or None,
                "is_verified": row.get("isVerified", "").lower() == "true",
                "source_photo_url": row.get("photoUrl", "").strip() or None,
                "scraped_at": scraped_at,
                "message": message,
            })
            
            stats["processed"] += 1
    
    # Preview mode
    if preview_count:
        print("\n" + "=" * 60)
        print("📧 MESSAGE PREVIEW")
        print("=" * 60)
        
        for i, lead in enumerate(leads[:preview_count]):
            print(f"\n--- Lead {i+1}: @{lead['username']} ({lead['fullName']}) ---")
            print(lead["message"])
            print()
        
        print("=" * 60)
        print(f"Showing {min(preview_count, len(leads))} of {len(leads)} leads")
        print("=" * 60)
        return stats
    
    # Store in database
    if store_db and DATABASE_URL:
        print("\n💾 Storing leads in database...")
        db_stats = store_leads_in_db(leads_for_db, campaign_name, template_name)
        stats["db_stored"] = db_stats.get("stored", 0)
        stats["db_updated"] = db_stats.get("updated", 0)
        print(f"   New: {stats['db_stored']}, Updated: {stats['db_updated']}")
    
    # Write output CSV
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["username", "message"])
        writer.writeheader()
        
        for lead in leads:
            writer.writerow({
                "username": lead["username"],
                "message": lead["message"],
            })
    
    print("\n" + "=" * 60)
    print("✅ LEADS PROCESSED SUCCESSFULLY")
    print("=" * 60)
    print(f"   Total rows:      {stats['total']}")
    print(f"   Processed:       {stats['processed']}")
    print(f"   Skipped:         {stats['skipped_no_username']} (no username)")
    print(f"   Output file:     {stats['output_file']}")
    print(f"   Template used:   {template_name}")
    print(f"   Campaign:        {campaign_name}")
    if store_db:
        print(f"   DB New:          {stats['db_stored']}")
        print(f"   DB Updated:      {stats['db_updated']}")
    print("=" * 60)
    print("\n🚀 Ready to run the DM agent:")
    print(f"   python implementation/instagram_dm_sales_agent.py")
    print()
    
    return stats


def main():
    parser = argparse.ArgumentParser(
        description="Process Instagram leads and generate personalized DMs"
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="Path to raw Instagram leads CSV"
    )
    parser.add_argument(
        "--output", "-o",
        default="implementation/instagram_leads.csv",
        help="Output path for processed leads (default: implementation/instagram_leads.csv)"
    )
    parser.add_argument(
        "--template", "-t",
        choices=["default", "short", "problem", "bold"],
        default="default",
        help="Message template to use (default: default)"
    )
    parser.add_argument(
        "--campaign", "-c",
        default="default",
        help="Campaign name for tracking (default: default)"
    )
    parser.add_argument(
        "--preview", "-p",
        type=int,
        default=None,
        help="Preview N messages without writing output"
    )
    parser.add_argument(
        "--no-db",
        action="store_true",
        help="Skip database storage"
    )
    
    args = parser.parse_args()
    
    process_leads(
        input_file=args.input,
        output_file=args.output,
        template_name=args.template,
        campaign_name=args.campaign,
        preview_count=args.preview,
        store_db=not args.no_db
    )


if __name__ == "__main__":
    main()
