#!/usr/bin/env python3
"""
Database exploration script for Creator OS database
"""
import psycopg2
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def explore_database():
    try:
        # Connect to database
        conn = psycopg2.connect(os.getenv('DATABASE_URL'))
        cursor = conn.cursor()
        
        print("=== Creator OS Database Schema ===\n")
        
        # Get all tables
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
            ORDER BY table_name;
        """)
        
        tables = cursor.fetchall()
        print(f"Found {len(tables)} tables:\n")
        
        for table in tables:
            table_name = table[0]
            print(f"📋 Table: {table_name}")
            
            # Get column information
            cursor.execute("""
                SELECT 
                    column_name, 
                    data_type, 
                    is_nullable,
                    column_default
                FROM information_schema.columns 
                WHERE table_name = %s 
                ORDER BY ordinal_position;
            """, (table_name,))
            
            columns = cursor.fetchall()
            for col in columns:
                nullable = "NULL" if col[2] == "YES" else "NOT NULL"
                default = f" DEFAULT {col[3]}" if col[3] else ""
                print(f"  • {col[0]:<20} {col[1]:<15} {nullable}{default}")
            
            # Get row count
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"  📊 Rows: {count}")
            
            # Show sample data if table has rows
            if count > 0:
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 3")
                samples = cursor.fetchall()
                column_names = [desc[0] for desc in cursor.description]
                print("  📝 Sample data:")
                for i, sample in enumerate(samples[:2]):  # Show max 2 rows
                    print(f"    Row {i+1}:")
                    for j, val in enumerate(sample):
                        if val is not None:
                            val_str = str(val)[:50]  # Truncate long values
                            if len(str(val)) > 50:
                                val_str += "..."
                            print(f"      {column_names[j]}: {val_str}")
            
            print("-" * 60)
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"Error exploring database: {e}")

if __name__ == "__main__":
    explore_database()