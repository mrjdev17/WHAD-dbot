"""
Simplified DBot Helper Functions
"""

import json
import sqlite3
from typing import Dict, List, Optional
from core.logging_config import log_info, log_error


def get_db_connection():
    """Get database connection"""
    import os
    db_path = os.path.join(os.getcwd(), 'instance', 'whad.db')
    return sqlite3.connect(db_path)


# Removed create_simple_default_presets - users create their own presets