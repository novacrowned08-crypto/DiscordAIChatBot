"""
Conversation Memory Management
Handles storing and retrieving conversation context for users.
"""

import logging
import asyncio
from typing import Dict, List, Optional, Any
from collections import defaultdict, deque
from datetime import datetime, timedelta
import json

logger = logging.getLogger(__name__)


class ConversationMemory:
    """Manages conversation memory and context for users."""
    
    def __init__(self, max_history_per_user: int = 50, context_window: int = 10):
        self.max_history_per_user = max_history_per_user
        self.context_window = context_window
        
        # Store conversations by channel_id -> user_id -> messages
        self.conversations: Dict[int, Dict[int, deque]] = defaultdict(lambda: defaultdict(lambda: deque(maxlen=max_history_per_user)))
        
        # Track last activity for cleanup
        self.last_activity: Dict[int, Dict[int, datetime]] = defaultdict(dict)
        
        # Track threads created by the bot
        self.bot_threads: set = set()
        
        # Start cleanup task
        self.cleanup_task = asyncio.create_task(self._cleanup_old_conversations())

    async def add_message(
        self, 
        channel_id: int, 
        user_id: int, 
        user_message: str, 
        bot_response: str
    ):
        """Add a message exchange to conversation memory."""
        try:
            conversation_entry = {
                "timestamp": datetime.utcnow().isoformat(),
                "user_message": user_message,
                "bot_response": bot_response
            }
            
            self.conversations[channel_id][user_id].append(conversation_entry)
            self.last_activity[channel_id][user_id] = datetime.utcnow()
            
            logger.debug(f"Added message to memory for user {user_id} in channel {channel_id}")
            
        except Exception as e:
            logger.error(f"Error adding message to memory: {e}")

    async def get_context(
        self, 
        channel_id: int, 
        user_id: int, 
        max_messages: Optional[int] = None
    ) -> List[Dict[str, str]]:
        """Get conversation context for a user in a channel."""
        try:
            if max_messages is None:
                max_messages = self.context_window
            
            user_history = self.conversations[channel_id][user_id]
            
            # Get the most recent messages up to max_messages
            recent_messages = list(user_history)[-max_messages:]
            
            # Update last activity
            self.last_activity[channel_id][user_id] = datetime.utcnow()
            
            return recent_messages
            
        except Exception as e:
            logger.error(f"Error getting context: {e}")
            return []

    def clear_user_history(self, channel_id: int, user_id: int):
        """Clear conversation history for a specific user in a channel."""
        try:
            if channel_id in self.conversations and user_id in self.conversations[channel_id]:
                self.conversations[channel_id][user_id].clear()
                
                # Remove from last activity if exists
                if channel_id in self.last_activity and user_id in self.last_activity[channel_id]:
                    del self.last_activity[channel_id][user_id]
                
                logger.info(f"Cleared history for user {user_id} in channel {channel_id}")
                
        except Exception as e:
            logger.error(f"Error clearing user history: {e}")

    def clear_channel_history(self, channel_id: int):
        """Clear all conversation history for a channel."""
        try:
            if channel_id in self.conversations:
                del self.conversations[channel_id]
            
            if channel_id in self.last_activity:
                del self.last_activity[channel_id]
            
            logger.info(f"Cleared all history for channel {channel_id}")
            
        except Exception as e:
            logger.error(f"Error clearing channel history: {e}")

    def get_user_message_count(self, channel_id: int, user_id: int) -> int:
        """Get the number of messages in a user's conversation history."""
        try:
            return len(self.conversations[channel_id][user_id])
        except Exception:
            return 0

    def get_channel_stats(self, channel_id: int) -> Dict[str, Any]:
        """Get statistics for a channel."""
        try:
            if channel_id not in self.conversations:
                return {"users": 0, "total_messages": 0}
            
            channel_conversations = self.conversations[channel_id]
            total_messages = sum(len(user_history) for user_history in channel_conversations.values())
            
            return {
                "users": len(channel_conversations),
                "total_messages": total_messages,
                "active_users": len([
                    user_id for user_id, last_time in self.last_activity[channel_id].items()
                    if datetime.utcnow() - last_time < timedelta(hours=24)
                ])
            }
            
        except Exception as e:
            logger.error(f"Error getting channel stats: {e}")
            return {"users": 0, "total_messages": 0}

    def register_bot_thread(self, thread_id: int):
        """Register a thread as created by the bot."""
        self.bot_threads.add(thread_id)

    def is_bot_thread(self, thread_id: int) -> bool:
        """Check if a thread was created by the bot."""
        return thread_id in self.bot_threads

    async def _cleanup_old_conversations(self):
        """Periodically clean up old conversations to manage memory."""
        while True:
            try:
                await asyncio.sleep(3600)  # Run cleanup every hour
                cutoff_time = datetime.utcnow() - timedelta(days=7)  # Remove conversations older than 7 days
                
                channels_to_remove = []
                for channel_id, channel_data in self.last_activity.items():
                    users_to_remove = []
                    
                    for user_id, last_time in channel_data.items():
                        if last_time < cutoff_time:
                            users_to_remove.append(user_id)
                    
                    # Remove old users
                    for user_id in users_to_remove:
                        if user_id in self.conversations[channel_id]:
                            del self.conversations[channel_id][user_id]
                        del channel_data[user_id]
                    
                    # Mark empty channels for removal
                    if not channel_data:
                        channels_to_remove.append(channel_id)
                
                # Remove empty channels
                for channel_id in channels_to_remove:
                    if channel_id in self.conversations:
                        del self.conversations[channel_id]
                    if channel_id in self.last_activity:
                        del self.last_activity[channel_id]
                
                if channels_to_remove or any(users_to_remove for users_to_remove in [[] for _ in range(len(channels_to_remove))]):
                    logger.info(f"Cleaned up old conversations: {len(channels_to_remove)} channels removed")
                
            except Exception as e:
                logger.error(f"Error in conversation cleanup: {e}")

    def export_conversation(self, channel_id: int, user_id: int) -> Dict[str, Any]:
        """Export a user's conversation for backup or analysis."""
        try:
            user_history = list(self.conversations[channel_id][user_id])
            return {
                "channel_id": channel_id,
                "user_id": user_id,
                "message_count": len(user_history),
                "messages": user_history,
                "last_activity": self.last_activity[channel_id].get(user_id, datetime.utcnow()).isoformat()
            }
        except Exception as e:
            logger.error(f"Error exporting conversation: {e}")
            return {}

    async def close(self):
        """Clean up resources."""
        if hasattr(self, 'cleanup_task'):
            self.cleanup_task.cancel()
            try:
                await self.cleanup_task
            except asyncio.CancelledError:
                pass
