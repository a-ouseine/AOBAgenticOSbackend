#!/bin/bash
# Instagram DM Agent - Cron Runner
# Sends 10 AI-personalized DMs per session
# Runs 15 times daily = 150 DMs/day
# Browser VISIBLE (not headless) so user can monitor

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
LOG_FILE="/Users/kevinbahrabadi/Downloads/agenticos-main/logs/instagram_dm.log"

# Run the agent (NO --headless = browser will pop up)
echo "========================================" >> "$LOG_FILE"
echo "$(date): Starting Instagram DM Agent" >> "$LOG_FILE"
echo "========================================" >> "$LOG_FILE"

# Use full path to python3 - NO headless flag so browser is visible
/usr/bin/python3 implementation/instagram_dm_sales_agent.py \
    --template ai \
    --limit 10 \
    >> "$LOG_FILE" 2>&1

EXIT_CODE=$?

echo "$(date): Agent finished with exit code $EXIT_CODE" >> "$LOG_FILE"
echo "" >> "$LOG_FILE"

exit $EXIT_CODE
