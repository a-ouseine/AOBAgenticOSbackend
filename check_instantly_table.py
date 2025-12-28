#!/usr/bin/env python3
"""
Check for the new instantly email super agent table
"""
import psycopg2
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def check_instantly_table():
    try:
        # Connect to database
        conn = psycopg2.connect(os.getenv('DATABASE_URL'))
        cursor = conn.cursor()
        
        # Look for tables with 'instantly' in the name
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND table_name ILIKE '%instantly%'
            ORDER BY table_name;
        """)
        
        tables = cursor.fetchall()
        print(f"Found {len(tables)} tables with 'instantly' in name:\n")
        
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
                print(f"  • {col[0]:<25} {col[1]:<15} {nullable}{default}")
            
            # Get row count
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"  📊 Rows: {count}")
            
            if count > 0:
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 2")
                samples = cursor.fetchall()
                column_names = [desc[0] for desc in cursor.description]
                print("  📝 Sample data:")
                for i, sample in enumerate(samples):
                    print(f"    Row {i+1}:")
                    for j, val in enumerate(sample):
                        if val is not None:
                            val_str = str(val)[:50]
                            if len(str(val)) > 50:
                                val_str += "..."
                            print(f"      {column_names[j]}: {val_str}")
            
            print("-" * 70)
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"Error checking database: {e}")

if __name__ == "__main__":
    check_instantly_table()