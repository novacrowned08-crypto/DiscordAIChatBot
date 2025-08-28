"""
Content Moderation System
Handles content filtering and safety checks.
"""

import logging
import re
import asyncio
from typing import Dict, List, Set, Any, Optional
from datetime import datetime, timedelta

from .ai_handler import AIHandler
from config.settings import Settings

logger = logging.getLogger(__name__)


class ContentModerator:
    """Handles content moderation and safety checks."""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.ai_handler = None  # Will be set later to avoid circular imports
        
        # Basic word filter (can be expanded)
        self.blocked_words = self._load_blocked_words()
        
        # Pattern filters
        self.spam_patterns = [
            re.compile(r'(.)\1{4,}'),  # Repeated characters
            re.compile(r'[A-Z]{10,}'),  # Excessive caps
            re.compile(r'(https?://\S+\s*){3,}')  # Multiple links
        ]
        
        # User behavior tracking
        self.user_violations: Dict[int, List[datetime]] = {}
        self.user_warnings: Dict[int, int] = {}

    def _load_blocked_words(self) -> Set[str]:
        """Load blocked words list."""
        # Basic set of obviously inappropriate words
        # In production, this would be loaded from a file or database
        blocked_words: Set[str] = set()
        # Add specific blocked words here as needed
        # This is kept minimal for the example
        return blocked_words

    async def is_content_safe(self, content: str, user_id: Optional[int] = None) -> bool:
        """Check if content is safe and appropriate."""
        try:
            # Quick local checks first
            if not self._basic_safety_check(content):
                if user_id:
                    await self._log_violation(user_id, "basic_filter")
                return False
            
            # Check for spam patterns
            if self._is_spam(content):
                if user_id:
                    await self._log_violation(user_id, "spam")
                return False
            
            # Use OpenAI moderation API for advanced checking
            if self.ai_handler:
                moderation_result = await self.ai_handler.moderate_content(content)
                if moderation_result.get("flagged", False):
                    if user_id:
                        await self._log_violation(user_id, "ai_moderation")
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error in content moderation: {e}")
            # Err on the side of caution
            return len(content.strip()) > 0 and len(content) < 5000

    def _basic_safety_check(self, content: str) -> bool:
        """Perform basic safety checks."""
        content_lower = content.lower()
        
        # Check blocked words
        for word in self.blocked_words:
            if word in content_lower:
                return False
        
        # Check length
        if len(content) > self.settings.MAX_MESSAGE_LENGTH * 2:
            return False
        
        # Check for excessive special characters
        special_char_count = sum(1 for char in content if not char.isalnum() and not char.isspace())
        if special_char_count > len(content) * 0.5:
            return False
        
        return True

    def _is_spam(self, content: str) -> bool:
        """Check if content appears to be spam."""
        for pattern in self.spam_patterns:
            if pattern.search(content):
                return True
        
        # Check for excessive repetition of words
        words = content.lower().split()
        if len(words) > 5:
            word_counts = {}
            for word in words:
                word_counts[word] = word_counts.get(word, 0) + 1
            
            # If any word appears more than 50% of the time, consider it spam
            max_count = max(word_counts.values())
            if max_count > len(words) * 0.5:
                return True
        
        return False

    async def _log_violation(self, user_id: int, violation_type: str):
        """Log a moderation violation for a user."""
        current_time = datetime.utcnow()
        
        # Add violation to user's history
        if user_id not in self.user_violations:
            self.user_violations[user_id] = []
        
        self.user_violations[user_id].append(current_time)
        
        # Clean old violations (older than 24 hours)
        cutoff_time = current_time - timedelta(hours=24)
        self.user_violations[user_id] = [
            v for v in self.user_violations[user_id] if v > cutoff_time
        ]
        
        # Update warnings
        violation_count = len(self.user_violations[user_id])
        if violation_count >= 3:  # 3 violations in 24 hours
            self.user_warnings[user_id] = self.user_warnings.get(user_id, 0) + 1
            logger.warning(f"User {user_id} has {violation_count} violations, total warnings: {self.user_warnings[user_id]}")

    def get_user_violation_count(self, user_id: int) -> int:
        """Get the number of recent violations for a user."""
        if user_id not in self.user_violations:
            return 0
        
        cutoff_time = datetime.utcnow() - timedelta(hours=24)
        recent_violations = [
            v for v in self.user_violations[user_id] if v > cutoff_time
        ]
        return len(recent_violations)

    def is_user_flagged(self, user_id: int) -> bool:
        """Check if a user is flagged for excessive violations."""
        return (
            self.get_user_violation_count(user_id) >= 5 or
            self.user_warnings.get(user_id, 0) >= 3
        )

    async def moderate_ai_response(self, response: str) -> str:
        """Moderate an AI-generated response before sending."""
        try:
            # Check if the response is safe
            if not await self.is_content_safe(response):
                return "I apologize, but I cannot provide that type of response."
            
            # Additional checks for AI responses
            if self._contains_harmful_instructions(response):
                return "I cannot provide instructions for harmful activities."
            
            # Check response length
            if len(response) > self.settings.MAX_MESSAGE_LENGTH:
                # Truncate response safely
                truncated = response[:self.settings.MAX_MESSAGE_LENGTH - 100]
                last_sentence = truncated.rfind('.')
                if last_sentence > 0:
                    truncated = truncated[:last_sentence + 1]
                return truncated + "\n\n*[Response truncated for length]*"
            
            return response
            
        except Exception as e:
            logger.error(f"Error moderating AI response: {e}")
            return "I apologize, but I encountered an error generating a response."

    def _contains_harmful_instructions(self, text: str) -> bool:
        """Check if text contains potentially harmful instructions."""
        harmful_keywords = [
            "how to hurt", "how to harm", "how to make", "bomb", "weapon",
            "illegal", "steal", "hack", "fraud", "scam"
        ]
        
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in harmful_keywords)

    def add_blocked_word(self, word: str):
        """Add a word to the blocked words list."""
        self.blocked_words.add(word.lower())

    def remove_blocked_word(self, word: str):
        """Remove a word from the blocked words list."""
        self.blocked_words.discard(word.lower())

    def get_moderation_stats(self) -> Dict[str, Any]:
        """Get moderation statistics."""
        total_violations = sum(len(violations) for violations in self.user_violations.values())
        flagged_users = sum(1 for user_id in self.user_violations.keys() if self.is_user_flagged(user_id))
        
        return {
            "total_violations": total_violations,
            "flagged_users": flagged_users,
            "users_with_violations": len(self.user_violations),
            "blocked_words_count": len(self.blocked_words)
        }

    def set_ai_handler(self, ai_handler: AIHandler):
        """Set the AI handler for advanced moderation."""
        self.ai_handler = ai_handler
