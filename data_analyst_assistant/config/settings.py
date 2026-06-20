import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'your-secret-key-change-in-production')

    DATABASE_CONFIG = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', 5432)),
        'database': os.getenv('DB_NAME', 'data_analyst'),
        'user': os.getenv('DB_USER', 'postgres'),
        'password': os.getenv('DB_PASSWORD', 'postgres'),
    }

    REDIS_CONFIG = {
        'host': os.getenv('REDIS_HOST', 'localhost'),
        'port': int(os.getenv('REDIS_PORT', 6379)),
        'db': int(os.getenv('REDIS_DB', 0)),
    }

    LLM_CONFIG = {
        'api_key': os.getenv('LLM_API_KEY', ''),
        'api_base': os.getenv('LLM_API_BASE', 'https://api.openai.com/v1'),
        'model': os.getenv('LLM_MODEL', 'gpt-3.5-turbo'),
        'temperature': float(os.getenv('LLM_TEMPERATURE', 0.1)),
    }

    CACHE_CONFIG = {
        'session_ttl': 3600,
        'query_result_ttl': 1800,
    }

    SERVER_CONFIG = {
        'host': os.getenv('SERVER_HOST', '0.0.0.0'),
        'port': int(os.getenv('SERVER_PORT', 5000)),
        'debug': os.getenv('SERVER_DEBUG', 'true').lower() == 'true',
    }


config = Config()
