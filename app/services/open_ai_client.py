from openai import AsyncOpenAI
from app.config import get_settings

client = AsyncOpenAI(api_key=get_settings().OPEN_AI_API_KEY)
