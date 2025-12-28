#!/bin/bash
# Agentic OS - Comment Responder Agent
# AI-powered comment responder using Claude

# Set PATH and Python packages
export PATH="/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PYTHONPATH="/Users/kevinbahrabadi/Library/Python/3.9/lib/python/site-packages:$PYTHONPATH"

# Set working directory
cd /Users/kevinbahrabadi/Downloads/agenticos-main

# Environment variables
export DATABASE_URL="postgresql://neondb_owner:npg_s7OxIb6qfPSL@ep-sparkling-hall-af9b80si.c-2.us-west-2.aws.neon.tech/neondb?sslmode=require"
export AYRSHARE_API_KEY="3E5D1FD5-74D64298-AA26D196-F39B8107"
export AYRSHARE_PROFILE_KEY="2C5BBFC0-DF9C4454-A2D1401A-203086F9"
export ANTHROPIC_API_KEY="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"

# Log timestamp
echo "=========================================="
echo "Running Comment Responder: $(date)"
echo "=========================================="

# Run with auto-reply enabled (limit 5 per run to avoid spam)
/usr/bin/python3 -W ignore implementation/ayrshare_comment_responder.py --auto-reply --limit 5

EXIT_CODE=$?

# Log completion
echo "Completed: $(date) (exit code: $EXIT_CODE)"
echo ""

exit $EXIT_CODE

