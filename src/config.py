import os
import yaml
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

def get_db_config():
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", 5432)),
        "dbname": os.getenv("DB_NAME", "test_base"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASS", "")
    }

def get_sla_config():
    config_path = Path(__file__).parent.parent / "sla_configs.yml"
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)