#!/bin/bash
# Instagram DM Agent - HEADLESS Cron Runner
# Runs in background without visible browser

# Load environment
source ~/.bashrc 2>/dev/null
source ~/.zshrc 2>/dev/null

# Change to project directory
cd /Users/kevinbahrabadi/Downloads/agenticos-main

# Set environment variables
export PATH="/usr/local/bin:/usr/bin:/bin:/Users/kevinbahrabadi/Library/Python/3.9/bin:$PATH"

# Load from .env file
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

# Log file
LOG_FILE="/Users/kevinbahrabadi/Downloads/agenticos-main/logs/instagram_dm_headless.log"

# Run the agent in HEADLESS mode
echo "========================================" >> "$LOG_FILE"
echo "$(date): Starting Instagram DM Agent (HEADLESS)" >> "$LOG_FILE"
echo "========================================" >> "$LOG_FILE"

/usr/bin/python3 implementation/instagram_dm_sales_agent.py \
    --template ai \
    --limit 10 \
    --headless \
    >> "$LOG_FILE" 2>&1

EXIT_CODE=$?

echo "$(date): Agent finished with exit code $EXIT_CODE" >> "$LOG_FILE"
echo "" >> "$LOG_FILE"

exit $EXIT_CODE

