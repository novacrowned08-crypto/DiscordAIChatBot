"""
AI Handler for DeepSeek R1 Integration
Manages AI model interactions and response generation.
"""

import logging
import asyncio
from typing import List, Dict, Any, Optional
from openai import AsyncOpenAI
import json

from config.settings import Settings

logger = logging.getLogger(__name__)


class AIHandler:
    """Handles AI model interactions using DeepSeek R1."""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        # Use DeepSeek R1 via OpenRouter (free)
        self.model = "deepseek/deepseek-r1:free"
        
        # Initialize DeepSeek client via OpenRouter (free access)
        self.client = AsyncOpenAI(
            api_key=settings.DEEPSEEK_API_KEY,
            base_url="https://openrouter.ai/api/v1"
        )
        
        # System prompt for the bot
        self.system_prompt = self._build_system_prompt()
        
        # Response cache for similar queries
        self.response_cache = {}

    def _build_system_prompt(self) -> str:
        """Build the system prompt for the AI."""
        return """You are a helpful and friendly Discord AI chatbot. Your role is to:

1. Provide helpful, accurate, and engaging responses to users
2. Maintain a conversational and approachable tone
3. Be respectful and inclusive in all interactions
4. Stay focused on the conversation topic
5. Admit when you don't know something
6. Avoid generating harmful, inappropriate, or offensive content
7. Keep responses concise but informative (under 2000 characters when possible)
8. Use Discord-friendly formatting (markdown) when appropriate

Remember that you're in a Discord server environment where multiple users may be participating in conversations. Be mindful of context and maintain conversation flow naturally."""

    async def generate_response(
        self, 
        message: str, 
        context: Optional[List[Dict[str, str]]] = None,
        user_id: Optional[int] = None
    ) -> str:
        """Generate an AI response to a user message."""
        try:
            # Build conversation messages
            messages = [{"role": "system", "content": self.system_prompt}]
            
            # Add conversation context if available
            if context:
                for msg in context[-self.settings.MAX_CONTEXT_MESSAGES:]:
                    messages.append({"role": "user", "content": msg["user_message"]})
                    messages.append({"role": "assistant", "content": msg["bot_response"]})
            
            # Add current message
            messages.append({"role": "user", "content": message})
            
            # Generate response using DeepSeek R1
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,  # type: ignore
                max_tokens=self.settings.MAX_TOKENS,
                temperature=0.6,  # DeepSeek R1 recommended temperature
                stream=False
            )
            
            ai_response = response.choices[0].message.content
            
            if not ai_response:
                return "I'm sorry, I couldn't generate a response to that."
            
            return ai_response.strip()
            
        except Exception as e:
            logger.error(f"Error generating AI response: {e}")
            return "I apologize, but I'm having trouble processing your request right now. Please try again later."

    async def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """Analyze the sentiment of a message."""
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a sentiment analysis expert. Analyze the sentiment of the text and provide a rating from 1 to 5 stars and a confidence score between 0 and 1. Respond with JSON in this format: {'sentiment': 'positive/negative/neutral', 'rating': number, 'confidence': number}"
                    },
                    {"role": "user", "content": text}
                ],
                response_format={"type": "json_object"},
                max_tokens=100
            )
            
            content = response.choices[0].message.content
            if not content:
                raise ValueError("Empty response from API")
            result = json.loads(content)
            return {
                "sentiment": result.get("sentiment", "neutral"),
                "rating": max(1, min(5, round(result.get("rating", 3)))),
                "confidence": max(0, min(1, result.get("confidence", 0.5)))
            }
            
        except Exception as e:
            logger.error(f"Error analyzing sentiment: {e}")
            return {"sentiment": "neutral", "rating": 3, "confidence": 0.0}

    async def moderate_content(self, text: str) -> Dict[str, Any]:
        """Use OpenAI moderation to check content safety."""
        try:
            response = await self.client.moderations.create(input=text)
            moderation = response.results[0]
            
            return {
                "flagged": moderation.flagged,
                "categories": dict(moderation.categories),
                "category_scores": dict(moderation.category_scores)
            }
            
        except Exception as e:
            logger.error(f"Error moderating content: {e}")
            return {"flagged": False, "categories": {}, "category_scores": {}}

    async def summarize_conversation(self, messages: List[Dict[str, str]]) -> str:
        """Summarize a conversation for context compression."""
        try:
            if not messages:
                return ""
            
            # Format messages for summarization
            conversation_text = "\n".join([
                f"User: {msg['user_message']}\nBot: {msg['bot_response']}"
                for msg in messages
            ])
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "Summarize this conversation concisely, focusing on key topics and context that would be useful for continuing the conversation."
                    },
                    {"role": "user", "content": conversation_text}
                ],
                max_tokens=200,
                temperature=0.3
            )
            
            summary = response.choices[0].message.content
            return summary.strip() if summary else ""
            
        except Exception as e:
            logger.error(f"Error summarizing conversation: {e}")
            return ""

    def get_token_count(self, text: str) -> int:
        """Estimate token count for a text string."""
        # Simple estimation: ~4 characters per token
        return len(text) // 4

    async def close(self):
        """Clean up resources."""
        await self.client.close()
