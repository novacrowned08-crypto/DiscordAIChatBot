"""
Utility functions and classes for the Discord bot.
"""

import logging
import time
import asyncio
from typing import Dict, List, Optional, Any
from collections import defaultdict, deque
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class RateLimiter:
    """Rate limiter to prevent spam and manage API costs."""
    
    def __init__(
        self, 
        max_requests: int = 10, 
        time_window: int = 60,
        burst_limit: int = 3,
        burst_window: int = 10
    ):
        self.max_requests = max_requests
        self.time_window = time_window
        self.burst_limit = burst_limit
        self.burst_window = burst_window
        
        # Track requests per user
        self.user_requests: Dict[int, deque] = defaultdict(lambda: deque())
        self.user_burst_requests: Dict[int, deque] = defaultdict(lambda: deque())

    def check_rate_limit(self, user_id: int) -> bool:
        """Check if a user is within rate limits."""
        current_time = time.time()
        
        # Clean old requests
        self._clean_old_requests(user_id, current_time)
        
        # Check burst limit (short-term)
        if len(self.user_burst_requests[user_id]) >= self.burst_limit:
            return False
        
        # Check regular limit (long-term)
        if len(self.user_requests[user_id]) >= self.max_requests:
            return False
        
        # Add current request
        self.user_requests[user_id].append(current_time)
        self.user_burst_requests[user_id].append(current_time)
        
        return True

    def _clean_old_requests(self, user_id: int, current_time: float):
        """Remove old requests from tracking."""
        # Clean regular requests
        cutoff_time = current_time - self.time_window
        while (self.user_requests[user_id] and 
               self.user_requests[user_id][0] < cutoff_time):
            self.user_requests[user_id].popleft()
        
        # Clean burst requests
        burst_cutoff_time = current_time - self.burst_window
        while (self.user_burst_requests[user_id] and 
               self.user_burst_requests[user_id][0] < burst_cutoff_time):
            self.user_burst_requests[user_id].popleft()

    def get_rate_limit_status(self, user_id: int) -> Dict[str, Any]:
        """Get current rate limit status for a user."""
        current_time = time.time()
        self._clean_old_requests(user_id, current_time)
        
        return {
            "requests_used": len(self.user_requests[user_id]),
            "max_requests": self.max_requests,
            "burst_used": len(self.user_burst_requests[user_id]),
            "burst_limit": self.burst_limit,
            "time_until_reset": self.time_window - (current_time - self.user_requests[user_id][0]) if self.user_requests[user_id] else 0
        }


def format_response(response: str, max_length: int = 2000) -> str:
    """Format a response for Discord, handling length limits."""
    if len(response) <= max_length:
        return response
    
    # Try to split at a sentence boundary
    sentences = response.split('. ')
    formatted_response = ""
    
    for sentence in sentences:
        if len(formatted_response + sentence + '. ') <= max_length - 50:
            formatted_response += sentence + '. '
        else:
            break
    
    if formatted_response:
        return formatted_response.strip() + "\n\n*[Response truncated]*"
    else:
        # If even the first sentence is too long, truncate it
        return response[:max_length - 50] + "...\n\n*[Response truncated]*"


def split_long_message(message: str, max_length: int = 2000) -> List[str]:
    """Split a long message into multiple parts for Discord."""
    if len(message) <= max_length:
        return [message]
    
    parts = []
    current_part = ""
    
    # Split by lines first
    lines = message.split('\n')
    
    for line in lines:
        if len(current_part + line + '\n') <= max_length:
            current_part += line + '\n'
        else:
            if current_part:
                parts.append(current_part.strip())
                current_part = line + '\n'
            else:
                # Line is too long, split it by words
                words = line.split(' ')
                for word in words:
                    if len(current_part + word + ' ') <= max_length:
                        current_part += word + ' '
                    else:
                        if current_part:
                            parts.append(current_part.strip())
                            current_part = word + ' '
                        else:
                            # Word is too long, truncate it
                            parts.append(word[:max_length - 3] + "...")
                            current_part = ""
    
    if current_part:
        parts.append(current_part.strip())
    
    return parts


def clean_mention(text: str, bot_id: int) -> str:
    """Clean bot mentions from text."""
    import re
    
    # Remove bot mention
    mention_pattern = f"<@!?{bot_id}>"
    text = re.sub(mention_pattern, "", text).strip()
    
    return text


def format_uptime(start_time: datetime) -> str:
    """Format bot uptime in a human-readable way."""
    uptime = datetime.utcnow() - start_time
    days = uptime.days
    hours, remainder = divmod(uptime.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if seconds or not parts:
        parts.append(f"{seconds}s")
    
    return " ".join(parts)


class MessageQueue:
    """Queue for managing message sending to avoid rate limits."""
    
    def __init__(self, max_queue_size: int = 100):
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=max_queue_size)
        self.worker_task: Optional[asyncio.Task] = None
        self.is_running = False

    async def start(self):
        """Start the message queue worker."""
        if not self.is_running:
            self.is_running = True
            self.worker_task = asyncio.create_task(self._worker())

    async def stop(self):
        """Stop the message queue worker."""
        self.is_running = False
        if self.worker_task:
            self.worker_task.cancel()
            try:
                await self.worker_task
            except asyncio.CancelledError:
                pass

    async def add_message(self, channel, content: str, **kwargs):
        """Add a message to the queue."""
        try:
            await self.queue.put({
                'channel': channel,
                'content': content,
                'kwargs': kwargs,
                'timestamp': time.time()
            })
        except asyncio.QueueFull:
            logger.warning("Message queue is full, dropping message")

    async def _worker(self):
        """Worker that processes the message queue."""
        while self.is_running:
            try:
                # Get message from queue with timeout
                message_data = await asyncio.wait_for(
                    self.queue.get(),
                    timeout=1.0
                )
                
                # Send the message
                await message_data['channel'].send(
                    message_data['content'],
                    **message_data['kwargs']
                )
                
                # Mark task as done
                self.queue.task_done()
                
                # Add small delay to respect rate limits
                await asyncio.sleep(0.5)
                
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Error in message queue worker: {e}")
                await asyncio.sleep(1)


def is_discord_url(url: str) -> bool:
    """Check if a URL is a Discord URL."""
    discord_domains = [
        'discord.gg',
        'discord.com',
        'discordapp.com',
        'cdn.discord.com',
        'cdn.discordapp.com'
    ]
    
    return any(domain in url for domain in discord_domains)


def extract_user_id_from_mention(mention: str) -> Optional[int]:
    """Extract user ID from Discord mention."""
    import re
    
    match = re.match(r'<@!?(\d+)>', mention)
    if match:
        return int(match.group(1))
    return None


def escape_markdown(text: str) -> str:
    """Escape Discord markdown characters."""
    markdown_chars = ['*', '_', '`', '~', '|', '\\']
    for char in markdown_chars:
        text = text.replace(char, '\\' + char)
    return text


def create_progress_bar(current: int, total: int, length: int = 20) -> str:
    """Create a simple progress bar."""
    if total == 0:
        return "█" * length
    
    filled = int(length * current / total)
    bar = "█" * filled + "░" * (length - filled)
    percentage = int(100 * current / total)
    
    return f"{bar} {percentage}%"
