#!/bin/bash
# Agentic OS - Comment Checker Agent
# Fetches and stores comments from all social platforms

# Set PATH and Python packages
export PATH="/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PYTHONPATH="/Users/kevinbahrabadi/Library/Python/3.9/lib/python/site-packages:$PYTHONPATH"

# Set working directory
cd /Users/kevinbahrabadi/Downloads/agenticos-main

# Environment variables
export DATABASE_URL="postgresql://neondb_owner:npg_s7OxIb6qfPSL@ep-sparkling-hall-af9b80si.c-2.us-west-2.aws.neon.tech/neondb?sslmode=require"
export AYRSHARE_API_KEY="3E5D1FD5-74D64298-AA26D196-F39B8107"
export AYRSHARE_PROFILE_KEY="2C5BBFC0-DF9C4454-A2D1401A-203086F9"

# Log timestamp
echo "=========================================="
echo "Running Comment Checker: $(date)"
echo "=========================================="

# Run the comment checker with --store flag
/usr/bin/python3 -W ignore implementation/ayrshare_comment_checker.py --store --recent 50

EXIT_CODE=$?

# Log completion
echo "Completed: $(date) (exit code: $EXIT_CODE)"
echo ""

exit $EXIT_CODE



