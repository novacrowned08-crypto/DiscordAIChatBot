"""
Configuration settings for the Discord AI Bot.
"""

import os
from typing import Optional


class Settings:
    """Configuration settings loaded from environment variables."""
    
    def __init__(self):
        # Discord Configuration
        self.DISCORD_TOKEN: str = os.getenv("DISCORD_TOKEN", "")
        self.COMMAND_PREFIX: str = os.getenv("COMMAND_PREFIX", "!")
        
        # DeepSeek R1 Configuration
        self.DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
        self.OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")  # Keep for backward compatibility
        self.OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "deepseek-reasoner")
        self.MAX_TOKENS: int = int(os.getenv("MAX_TOKENS", "1000"))
        self.TEMPERATURE: float = float(os.getenv("TEMPERATURE", "0.7"))
        
        # Bot Behavior Settings
        self.MAX_MESSAGE_LENGTH: int = int(os.getenv("MAX_MESSAGE_LENGTH", "2000"))
        self.MAX_CONTEXT_MESSAGES: int = int(os.getenv("MAX_CONTEXT_MESSAGES", "10"))
        self.RESPONSE_TIMEOUT: int = int(os.getenv("RESPONSE_TIMEOUT", "30"))
        
        # Rate Limiting
        self.RATE_LIMIT_REQUESTS: int = int(os.getenv("RATE_LIMIT_REQUESTS", "10"))
        self.RATE_LIMIT_WINDOW: int = int(os.getenv("RATE_LIMIT_WINDOW", "60"))
        self.BURST_LIMIT: int = int(os.getenv("BURST_LIMIT", "3"))
        self.BURST_WINDOW: int = int(os.getenv("BURST_WINDOW", "10"))
        
        # Moderation Settings
        self.ENABLE_CONTENT_MODERATION: bool = os.getenv("ENABLE_CONTENT_MODERATION", "true").lower() == "true"
        self.MODERATION_THRESHOLD: float = float(os.getenv("MODERATION_THRESHOLD", "0.7"))
        
        # Logging
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
        self.LOG_FILE: str = os.getenv("LOG_FILE", "bot.log")
        
        # Development Settings
        self.DEBUG_MODE: bool = os.getenv("DEBUG_MODE", "false").lower() == "true"
        self.DEVELOPMENT_GUILD_ID: Optional[int] = None
        dev_guild = os.getenv("DEVELOPMENT_GUILD_ID")
        if dev_guild:
            try:
                self.DEVELOPMENT_GUILD_ID = int(dev_guild)
            except ValueError:
                pass

    def validate(self) -> bool:
        """Validate that required settings are present."""
        required_settings = [
            ("DISCORD_TOKEN", self.DISCORD_TOKEN),
            ("OPENAI_API_KEY", self.OPENAI_API_KEY)
        ]
        
        missing_settings = []
        for name, value in required_settings:
            if not value:
                missing_settings.append(name)
        
        if missing_settings:
            print(f"Missing required environment variables: {', '.join(missing_settings)}")
            return False
        
        return True

    def __str__(self) -> str:
        """String representation of settings (without sensitive data)."""
        return f"""Discord AI Bot Settings:
- Command Prefix: {self.COMMAND_PREFIX}
- OpenAI Model: {self.OPENAI_MODEL}
- Max Tokens: {self.MAX_TOKENS}
- Temperature: {self.TEMPERATURE}
- Max Message Length: {self.MAX_MESSAGE_LENGTH}
- Max Context Messages: {self.MAX_CONTEXT_MESSAGES}
- Rate Limit: {self.RATE_LIMIT_REQUESTS} requests per {self.RATE_LIMIT_WINDOW}s
- Content Moderation: {self.ENABLE_CONTENT_MODERATION}
- Debug Mode: {self.DEBUG_MODE}"""
