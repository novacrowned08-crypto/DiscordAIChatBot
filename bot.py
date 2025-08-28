#!/usr/bin/env python3
"""
Discord AI Chatbot - Main Entry Point
A Discord bot that uses OpenAI GPT for intelligent conversation responses.
"""

import asyncio
import logging
import os
import sys
from pathlib import Path
from keep_alive import keep_alive
keep_alive()
# Add the project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from bot.discord_bot import DiscordAIBot
from config.settings import Settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('bot.log')
    ]
)

logger = logging.getLogger(__name__)


async def main():
    """Main entry point for the Discord AI bot."""
    try:
        # Load settings
        settings = Settings()
        
        # Validate required environment variables
        if not settings.DISCORD_TOKEN:
            logger.error("DISCORD_TOKEN not found in environment variables")
            return
        
        if not settings.DEEPSEEK_API_KEY:
            logger.error("DEEPSEEK_API_KEY not found in environment variables")
            return
        
        # Create and start the bot
        bot = DiscordAIBot(settings)
        logger.info("Starting Discord AI Bot...")
        
        await bot.start(settings.DISCORD_TOKEN)
        
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        raise


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot shutdown initiated")
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")
        sys.exit(1)
