#!/usr/bin/env python3
"""
Quora Answer Agent

Automates finding and answering relevant Quora questions to build
brand visibility and SEO presence.

Usage:
    python quora_answer_agent.py                    # Run with default topics
    python quora_answer_agent.py --topic "AI tools" # Search specific topic
    python quora_answer_agent.py --scrape-only      # Just find questions, don't answer

Features:
    - Session persistence (login once, reuse cookies)
    - Rate limiting to avoid detection
    - Database tracking of answered questions
    - AI-assisted answer generation (optional)
"""

import csv
import json
import time
import random
import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict

from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page
from colorama import Fore, Style, init

init(autoreset=True)

from quora_agent_config import (
    QUORA_EMAIL,
    QUORA_PASSWORD,
    QUORA_BASE_URL,
    QUORA_LOGIN_URL,
    QUORA_SEARCH_URL,
    SEARCH_TOPICS,
    BRAND_NAME,
    BRAND_DESCRIPTION,
    DELAY_BETWEEN_ANSWERS,
    DELAY_BETWEEN_SEARCHES,
    MAX_ANSWERS_PER_DAY,
    BATCH_SIZE,
    HEADLESS,
    SLOW_MO,
    SESSION_FILE,
    ANSWERS_LOG_FILE,
    DATABASE_URL,
    validate_config,
    print_config,
)


class QuoraAnswerAgent:
    """Playwright-based Quora automation agent."""
    
    def __init__(self, headless: bool = None):
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.answers_posted_today = 0
        self.session_file = Path(SESSION_FILE)
        self.headless = headless if headless is not None else HEADLESS
        self.questions_found: List[Dict] = []
        
    def log(self, message: str, level: str = "info"):
        """Colored logging."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        colors = {
            "info": Fore.CYAN,
            "success": Fore.GREEN,
            "warning": Fore.YELLOW,
            "error": Fore.RED,
        }
        color = colors.get(level, Fore.WHITE)
        print(f"{Fore.WHITE}[{timestamp}] {color}{message}{Style.RESET_ALL}")
    
    def random_delay(self, min_seconds: float, max_seconds: float):
        """Add random delay to simulate human behavior."""
        delay = random.uniform(min_seconds, max_seconds)
        self.log(f"⏳ Waiting {delay:.1f}s...", "info")
        time.sleep(delay)
    
    def start_browser(self):
        """Initialize Playwright browser."""
        self.log("🚀 Starting browser...", "info")
        
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=self.headless,
            slow_mo=SLOW_MO,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ]
        )
        
        # Load session if exists
        if self.session_file.exists():
            self.log("📂 Loading saved session...", "info")
            with open(self.session_file, "r") as f:
                storage_state = json.load(f)
            self.context = self.browser.new_context(
                storage_state=storage_state,
                viewport={"width": 1280, "height": 800},
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            )
        else:
            self.context = self.browser.new_context(
                viewport={"width": 1280, "height": 800},
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            )
        
        self.page = self.context.new_page()
        self.log("✅ Browser started", "success")
    
    def save_session(self):
        """Save browser session for reuse."""
        if self.context:
            storage_state = self.context.storage_state()
            with open(self.session_file, "w") as f:
                json.dump(storage_state, f)
            self.log("💾 Session saved", "success")
    
    def close_browser(self):
        """Clean up browser resources."""
        if self.context:
            self.save_session()
            self.context.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()
        self.log("🔒 Browser closed", "info")
    
    def is_logged_in(self) -> bool:
        """Check if we're logged into Quora."""
        try:
            self.page.goto(QUORA_BASE_URL, wait_until="domcontentloaded", timeout=15000)
            self.random_delay(2, 4)
            
            # Check for profile menu or logged-in indicators
            logged_in_selectors = [
                '[data-functional-selector="profile-photo"]',
                'div[class*="LoggedInHeader"]',
                'a[href*="/profile/"]',
                '.q-click-wrapper img[src*="profile"]',
            ]
            
            for selector in logged_in_selectors:
                try:
                    if self.page.locator(selector).first.is_visible(timeout=2000):
                        return True
                except:
                    continue
            
            # Check for login form (means not logged in)
            if self.page.locator('input[placeholder*="Email"]').count() > 0:
                return False
            if self.page.locator('button:has-text("Log in")').count() > 0:
                return False
                
            return False
        except Exception as e:
            self.log(f"Error checking login status: {e}", "error")
            return False
    
    def login(self) -> bool:
        """Log into Quora."""
        try:
            self.log("🔐 Logging into Quora...", "info")
            
            self.page.goto(QUORA_LOGIN_URL, wait_until="domcontentloaded")
            self.random_delay(2, 3)
            
            # Click login if needed
            login_btn = self.page.locator('button:has-text("Log in")').first
            if login_btn.is_visible(timeout=3000):
                login_btn.click()
                self.random_delay(1, 2)
            
            # Enter email
            email_input = self.page.locator('input[placeholder*="Email"]').first
            email_input.fill(QUORA_EMAIL)
            self.random_delay(0.5, 1)
            
            # Enter password
            password_input = self.page.locator('input[type="password"]').first
            password_input.fill(QUORA_PASSWORD)
            self.random_delay(0.5, 1)
            
            # Click login button
            submit_btn = self.page.locator('button[type="submit"], button:has-text("Login")').first
            submit_btn.click()
            
            self.log("⏳ Waiting for login... (complete 2FA if prompted)", "warning")
            
            # Wait for login to complete - give time for 2FA
            for _ in range(60):  # Wait up to 60 seconds for manual 2FA
                time.sleep(1)
                if self.is_logged_in():
                    self.save_session()
                    self.log("✅ Login successful!", "success")
                    return True
            
            self.log("❌ Login timed out", "error")
            return False
            
        except Exception as e:
            self.log(f"❌ Login failed: {e}", "error")
            return False
    
    def search_questions(self, topic: str) -> List[Dict]:
        """Search Quora for questions on a topic."""
        questions = []
        
        try:
            self.log(f"🔍 Searching for: {topic}", "info")
            
            search_url = f"{QUORA_SEARCH_URL}{topic.replace(' ', '%20')}&type=question"
            self.page.goto(search_url, wait_until="domcontentloaded", timeout=20000)
            self.random_delay(2, 4)
            
            # Scroll to load more questions
            for _ in range(3):
                self.page.keyboard.press("End")
                time.sleep(1)
            
            # Find question links
            question_links = self.page.locator('a[href*="/answer"]').all()
            
            for link in question_links[:10]:  # Limit to 10 per topic
                try:
                    href = link.get_attribute("href")
                    text = link.inner_text().strip()
                    
                    if href and text and len(text) > 20:
                        question_url = f"{QUORA_BASE_URL}{href}" if href.startswith("/") else href
                        
                        # Extract question URL (remove /answer suffix)
                        question_url = question_url.replace("/answer", "")
                        
                        questions.append({
                            "topic": topic,
                            "question": text[:200],  # Truncate long questions
                            "url": question_url,
                            "found_at": datetime.now().isoformat(),
                        })
                except:
                    continue
            
            self.log(f"📋 Found {len(questions)} questions for '{topic}'", "success")
            
        except Exception as e:
            self.log(f"❌ Search failed: {e}", "error")
        
        return questions
    
    def get_answered_questions(self) -> set:
        """Get URLs of already-answered questions from database."""
        answered = set()
        
        # Try database first
        if DATABASE_URL:
            try:
                import psycopg2
                conn = psycopg2.connect(DATABASE_URL)
                cursor = conn.cursor()
                cursor.execute('SELECT question_url FROM quora_answers')
                for row in cursor.fetchall():
                    if row[0]:
                        answered.add(row[0])
                cursor.close()
                conn.close()
                self.log(f"📊 Database: {len(answered)} already answered", "info")
            except Exception as e:
                self.log(f"⚠️ DB error: {e}", "warning")
        
        # Also check CSV log
        log_path = Path(ANSWERS_LOG_FILE)
        if log_path.exists():
            try:
                with open(log_path, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        answered.add(row.get("question_url", ""))
            except:
                pass
        
        return answered
    
    def go_to_question(self, question_url: str) -> bool:
        """Navigate to a question page."""
        try:
            self.page.goto(question_url, wait_until="domcontentloaded", timeout=20000)
            self.random_delay(2, 3)
            return True
        except Exception as e:
            self.log(f"❌ Failed to load question: {e}", "error")
            return False
    
    def click_answer_button(self) -> bool:
        """Click the 'Answer' button on a question page."""
        try:
            answer_buttons = [
                'button:has-text("Answer")',
                '[data-functional-selector="answer_button"]',
                'a:has-text("Answer")',
                '.q-click-wrapper:has-text("Answer")',
            ]
            
            for selector in answer_buttons:
                try:
                    btn = self.page.locator(selector).first
                    if btn.is_visible(timeout=2000):
                        btn.click()
                        self.random_delay(1, 2)
                        return True
                except:
                    continue
            
            self.log("❌ Answer button not found", "error")
            return False
            
        except Exception as e:
            self.log(f"❌ Error clicking answer: {e}", "error")
            return False
    
    def type_answer(self, answer_text: str) -> bool:
        """Type the answer in the text editor."""
        try:
            # Find the editor
            editor_selectors = [
                '[contenteditable="true"]',
                '.public-DraftEditor-content',
                'div[data-placeholder*="Write your answer"]',
                '.q-text-input',
            ]
            
            for selector in editor_selectors:
                try:
                    editor = self.page.locator(selector).first
                    if editor.is_visible(timeout=3000):
                        editor.click()
                        self.random_delay(0.5, 1)
                        
                        # Type the answer with human-like delays
                        editor.fill(answer_text)
                        self.random_delay(1, 2)
                        return True
                except:
                    continue
            
            self.log("❌ Editor not found", "error")
            return False
            
        except Exception as e:
            self.log(f"❌ Error typing answer: {e}", "error")
            return False
    
    def submit_answer(self) -> bool:
        """Click the submit/post button."""
        try:
            submit_buttons = [
                'button:has-text("Post")',
                'button:has-text("Submit")',
                'button[type="submit"]',
                '[data-functional-selector="submit_answer"]',
            ]
            
            for selector in submit_buttons:
                try:
                    btn = self.page.locator(selector).first
                    if btn.is_visible(timeout=2000):
                        btn.click()
                        self.random_delay(2, 3)
                        self.log("✅ Answer submitted!", "success")
                        return True
                except:
                    continue
            
            self.log("❌ Submit button not found", "error")
            return False
            
        except Exception as e:
            self.log(f"❌ Error submitting: {e}", "error")
            return False
    
    def post_answer(self, question: Dict, answer_text: str) -> bool:
        """Full flow: go to question, write answer, submit."""
        try:
            self.log(f"📝 Answering: {question['question'][:60]}...", "info")
            
            if not self.go_to_question(question["url"]):
                return False
            
            if not self.click_answer_button():
                return False
            
            if not self.type_answer(answer_text):
                return False
            
            if not self.submit_answer():
                return False
            
            # Log success
            self.log_answer(question, answer_text, success=True)
            self.store_in_database(question, answer_text, success=True)
            self.answers_posted_today += 1
            
            return True
            
        except Exception as e:
            self.log(f"❌ Failed to post answer: {e}", "error")
            self.log_answer(question, answer_text, success=False, error=str(e))
            return False
    
    def log_answer(self, question: Dict, answer: str, success: bool, error: str = None):
        """Log answer attempt to CSV."""
        log_path = Path(ANSWERS_LOG_FILE)
        is_new = not log_path.exists()
        
        with open(log_path, "a", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            if is_new:
                writer.writerow(["question_url", "question_text", "topic", "answer_preview", "success", "error", "timestamp"])
            writer.writerow([
                question["url"],
                question["question"][:100],
                question.get("topic", ""),
                answer[:100],
                success,
                error or "",
                datetime.now().isoformat(),
            ])
    
    def store_in_database(self, question: Dict, answer: str, success: bool, error: str = None):
        """Store answer record in database."""
        if not DATABASE_URL:
            return
            
        try:
            import psycopg2
            conn = psycopg2.connect(DATABASE_URL)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO quora_answers (question_url, question_text, topic, answer_text, success, error, posted_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (question_url) DO UPDATE SET
                    answer_text = EXCLUDED.answer_text,
                    success = EXCLUDED.success,
                    error = EXCLUDED.error,
                    posted_at = EXCLUDED.posted_at
            ''', (
                question["url"],
                question["question"],
                question.get("topic", ""),
                answer,
                success,
                error,
                datetime.now(),
            ))
            
            conn.commit()
            cursor.close()
            conn.close()
            self.log("💾 Saved to database", "info")
            
        except Exception as e:
            self.log(f"⚠️ DB save failed: {e}", "warning")
    
    def generate_answer(self, question: Dict) -> str:
        """
        Generate an answer for the question.
        
        For now, returns a placeholder. In production, you'd use:
        - OpenAI API
        - Claude API
        - Or manual review queue
        """
        # TODO: Integrate with OpenAI/Claude for AI-generated answers
        # For now, return a template that needs manual customization
        
        placeholder = f"""
This is a placeholder answer for: {question['question'][:100]}

To use AI-generated answers, integrate with OpenAI or Claude API.
The agent will then generate contextual, helpful answers that naturally 
mention {BRAND_NAME} when relevant.

Topic: {question.get('topic', 'General')}
"""
        return placeholder.strip()
    
    def run(self, topics: List[str] = None, scrape_only: bool = False, answer_text: str = None):
        """Main execution loop."""
        try:
            validate_config()
        except ValueError as e:
            self.log(str(e), "error")
            return
        
        print_config()
        
        topics = topics or SEARCH_TOPICS
        
        try:
            self.start_browser()
            
            # Check login
            if self.is_logged_in():
                self.log("✅ Already logged in!", "success")
            else:
                if not self.login():
                    self.log("❌ Could not log in. Exiting.", "error")
                    return
            
            # Get already answered questions
            answered_urls = self.get_answered_questions()
            
            # Search for questions
            all_questions = []
            for topic in topics:
                questions = self.search_questions(topic)
                # Filter out already answered
                new_questions = [q for q in questions if q["url"] not in answered_urls]
                all_questions.extend(new_questions)
                self.random_delay(DELAY_BETWEEN_SEARCHES, DELAY_BETWEEN_SEARCHES + 30)
            
            self.log(f"\n📊 Found {len(all_questions)} new questions to answer\n", "success")
            
            if scrape_only:
                # Just print the questions found
                for i, q in enumerate(all_questions[:20], 1):
                    print(f"{i}. [{q['topic']}] {q['question'][:80]}...")
                    print(f"   URL: {q['url']}\n")
                return
            
            # Answer questions
            questions_to_answer = all_questions[:BATCH_SIZE]
            
            for question in questions_to_answer:
                if self.answers_posted_today >= MAX_ANSWERS_PER_DAY:
                    self.log(f"🛑 Reached daily limit ({MAX_ANSWERS_PER_DAY})", "warning")
                    break
                
                # Generate or use provided answer
                if answer_text:
                    answer = answer_text
                else:
                    answer = self.generate_answer(question)
                    self.log("⚠️ Using placeholder answer - integrate AI for real answers", "warning")
                
                # Post the answer
                success = self.post_answer(question, answer)
                
                if success:
                    self.log(f"✅ Posted answer ({self.answers_posted_today}/{MAX_ANSWERS_PER_DAY})", "success")
                    self.random_delay(DELAY_BETWEEN_ANSWERS, DELAY_BETWEEN_ANSWERS + 60)
                else:
                    self.random_delay(30, 60)  # Shorter delay on failure
            
            self.log(f"\n🏁 Session complete. Answers posted: {self.answers_posted_today}", "success")
            
        except KeyboardInterrupt:
            self.log("\n⚠️ Interrupted by user", "warning")
        except Exception as e:
            self.log(f"❌ Error: {e}", "error")
        finally:
            self.close_browser()


def main():
    parser = argparse.ArgumentParser(description="Quora Answer Agent")
    parser.add_argument(
        "--topic", "-t",
        type=str,
        help="Specific topic to search for"
    )
    parser.add_argument(
        "--topics",
        nargs="+",
        help="Multiple topics to search"
    )
    parser.add_argument(
        "--scrape-only",
        action="store_true",
        help="Only find questions, don't post answers"
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run in headless mode"
    )
    
    args = parser.parse_args()
    
    topics = None
    if args.topic:
        topics = [args.topic]
    elif args.topics:
        topics = args.topics
    
    agent = QuoraAnswerAgent(headless=args.headless)
    agent.run(topics=topics, scrape_only=args.scrape_only)


if __name__ == "__main__":
    main()

