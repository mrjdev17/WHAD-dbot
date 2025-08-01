"""
DBot Helper Functions
Core database operations and configuration management for DBot integration
"""

import json
import sqlite3
from typing import Dict, List, Optional, Tuple
from core.logging_config import log_info, log_error, log_warn
from core.dbot_preset import DBotPreset


def get_db_connection():
    """Get database connection using the same configuration as main application"""
    import os
    
    # Use the same DATABASE_URL logic as the main application
    DATABASE_URL = os.environ.get('DATABASE_URL')
    
    if DATABASE_URL:
        # Production: Use PostgreSQL (Railway or other cloud database)
        try:
            import psycopg2
            from urllib.parse import urlparse
            
            # Handle both postgres:// and postgresql:// schemes (Railway compatibility)
            if DATABASE_URL.startswith('postgres://'):
                DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)
            
            # Parse the database URL
            result = urlparse(DATABASE_URL)
            
            # Create PostgreSQL connection
            conn = psycopg2.connect(
                host=result.hostname,
                port=result.port or 5432,
                database=result.path[1:],  # Remove leading slash
                user=result.username,
                password=result.password
            )
            
            # Set autocommit to False to match SQLite behavior
            conn.autocommit = False
            
            return conn
            
        except ImportError as e:
            raise Exception("psycopg2-binary not installed. This is required for PostgreSQL connections on Railway.") from e
        except Exception as e:
            raise Exception(f"Failed to connect to PostgreSQL database: {e}") from e
    else:
        # Local development: Use SQLite
        import sqlite3
        
        # Ensure instance directory exists
        instance_dir = os.path.join(os.getcwd(), 'instance')
        os.makedirs(instance_dir, exist_ok=True)
        
        db_path = os.path.join(instance_dir, 'whad.db')
        
        return sqlite3.connect(db_path)


def get_db_param_placeholder(conn):
    """Get the correct parameter placeholder for the database type"""
    return '%s' if hasattr(conn, 'server_version') else '?'


def get_table_columns(conn, table_name):
    """Get column names for a table (compatible with both SQLite and PostgreSQL)"""
    cursor = conn.cursor()
    is_postgresql = hasattr(conn, 'server_version')
    
    if is_postgresql:
        cursor.execute("""
            SELECT column_name FROM information_schema.columns 
            WHERE table_name = %s
        """, (table_name,))
        return [row[0] for row in cursor.fetchall()]
    else:
        cursor.execute(f"PRAGMA table_info({table_name})")
        return [col[1] for col in cursor.fetchall()]


def table_exists(conn, table_name):
    """Check if a table exists (compatible with both SQLite and PostgreSQL)"""
    cursor = conn.cursor()
    is_postgresql = hasattr(conn, 'server_version')
    
    if is_postgresql:
        cursor.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = %s
            )
        """, (table_name,))
        return cursor.fetchone()[0]
    else:
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
        return cursor.fetchone() is not None


def init_dbot_tables():
    """Initialize DBot-related database tables with migration support for both SQLite and PostgreSQL"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Detect database type
        is_postgresql = hasattr(conn, 'server_version')  # psycopg2 connection has this attribute
        
        # Create sequence for PostgreSQL primary keys (PostgreSQL compatibility)
        if is_postgresql:
            try:
                cursor.execute("CREATE SEQUENCE IF NOT EXISTS dbot_config_id_seq")
                cursor.execute("CREATE SEQUENCE IF NOT EXISTS dbot_presets_id_seq")
                cursor.execute("CREATE SEQUENCE IF NOT EXISTS dbot_groups_id_seq") 
                cursor.execute("CREATE SEQUENCE IF NOT EXISTS dbot_copy_tasks_id_seq")
            except Exception:
                pass  # Sequences might already exist
        
        # DBot configuration table
        if is_postgresql:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS dbot_config (
                    id SERIAL PRIMARY KEY,
                    api_key TEXT NOT NULL,
                    api_base_url TEXT DEFAULT 'https://api-bot-v1.dbotx.com',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
        else:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS dbot_config (
                    id INTEGER PRIMARY KEY,
                    api_key TEXT NOT NULL,
                    api_base_url TEXT DEFAULT 'https://api-bot-v1.dbotx.com',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
        
        # Check if dbot_presets table exists and get columns
        presets_table_exists = table_exists(conn, 'dbot_presets')
        columns = get_table_columns(conn, 'dbot_presets') if presets_table_exists else []
        
        if presets_table_exists:
            # Add missing columns with proper migration for both database types
            def add_column_if_missing(column_name, column_def, default_value=None):
                if column_name not in columns:
                    try:
                        if is_postgresql:
                            cursor.execute(f'ALTER TABLE dbot_presets ADD COLUMN {column_name} {column_def}')
                            if default_value is not None:
                                cursor.execute(f'UPDATE dbot_presets SET {column_name} = %s WHERE {column_name} IS NULL', (default_value,))
                        else:
                            cursor.execute(f'ALTER TABLE dbot_presets ADD COLUMN {column_name} {column_def}')
                        log_info(f"Added {column_name} column to dbot_presets")
                    except Exception as e:
                        log_warn(f"Could not add column {column_name}: {e}")
            
            add_column_if_missing('description', 'TEXT')
            add_column_if_missing('use_segmented_tp', 'BOOLEAN DEFAULT FALSE', False)
            add_column_if_missing('preferred_tp_strategy', "VARCHAR(20) DEFAULT 'conservative'", 'conservative')
            add_column_if_missing('base_sl_percent', 'REAL DEFAULT 0.3', 0.3)
            add_column_if_missing('segmented_tp_json', 'TEXT')
            add_column_if_missing('segmented_sl_json', 'TEXT')
            add_column_if_missing('is_active', 'BOOLEAN DEFAULT TRUE', True)
            add_column_if_missing('created_at', 'TIMESTAMP DEFAULT CURRENT_TIMESTAMP')
            add_column_if_missing('updated_at', 'TIMESTAMP DEFAULT CURRENT_TIMESTAMP')
            
            if 'user_id' not in columns:
                add_column_if_missing('user_id', 'INTEGER')
                # Set all existing presets to admin user (id=1) as a migration strategy
                if is_postgresql:
                    cursor.execute('UPDATE dbot_presets SET user_id = %s WHERE user_id IS NULL', (1,))
                else:
                    cursor.execute('UPDATE dbot_presets SET user_id = 1 WHERE user_id IS NULL')
                log_info("Added user_id column to dbot_presets - assigned existing presets to admin")
        else:
            # Create table with all columns for both database types
            if is_postgresql:
                cursor.execute('''
                    CREATE TABLE dbot_presets (
                        id SERIAL PRIMARY KEY,
                        user_id INTEGER NOT NULL,
                        name VARCHAR(50) NOT NULL,
                        description TEXT,
                        buy_settings_json TEXT NOT NULL,
                        sell_settings_json TEXT NOT NULL,
                        use_segmented_tp BOOLEAN DEFAULT FALSE,
                        preferred_tp_strategy VARCHAR(20) DEFAULT 'conservative',
                        base_sl_percent REAL DEFAULT 0.3,
                        segmented_tp_json TEXT,
                        segmented_sl_json TEXT,
                        is_active BOOLEAN DEFAULT TRUE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(user_id, name)
                    )
                ''')
            else:
                cursor.execute('''
                    CREATE TABLE dbot_presets (
                        id INTEGER PRIMARY KEY,
                        user_id INTEGER NOT NULL,
                        name VARCHAR(50) NOT NULL,
                        description TEXT,
                        buy_settings_json TEXT NOT NULL,
                        sell_settings_json TEXT NOT NULL,
                        use_segmented_tp BOOLEAN DEFAULT FALSE,
                        preferred_tp_strategy VARCHAR(20) DEFAULT 'conservative',
                        base_sl_percent REAL DEFAULT 0.3,
                        segmented_tp_json TEXT,
                        segmented_sl_json TEXT,
                        is_active BOOLEAN DEFAULT TRUE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(user_id, name)
                    )
                ''')
        
        # DBot groups table
        if is_postgresql:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS dbot_groups (
                    id SERIAL PRIMARY KEY,
                    tier VARCHAR(20) NOT NULL,
                    dbot_group_id VARCHAR(50) NOT NULL,
                    group_name VARCHAR(100) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
        else:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS dbot_groups (
                    id INTEGER PRIMARY KEY,
                    tier VARCHAR(20) NOT NULL,
                    dbot_group_id VARCHAR(50) NOT NULL,
                    group_name VARCHAR(100) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
        
        # User copy tasks tracking
        if is_postgresql:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS dbot_copy_tasks (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    wallet_address VARCHAR(100) NOT NULL,
                    preset_name VARCHAR(50) NOT NULL,
                    group_tier VARCHAR(20) NOT NULL,
                    tp_strategy VARCHAR(20),
                    dbot_task_id VARCHAR(50) NOT NULL,
                    task_name VARCHAR(200) NOT NULL,
                    status VARCHAR(20) DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
        else:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS dbot_copy_tasks (
                    id INTEGER PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    wallet_address VARCHAR(100) NOT NULL,
                    preset_name VARCHAR(50) NOT NULL,
                    group_tier VARCHAR(20) NOT NULL,
                    tp_strategy VARCHAR(20),
                    dbot_task_id VARCHAR(50) NOT NULL,
                    task_name VARCHAR(200) NOT NULL,
                    status VARCHAR(20) DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
        
        conn.commit()
        conn.close()
        log_info("DBot database tables initialized successfully")
        return True
        
    except Exception as e:
        log_error(f"Error initializing DBot tables: {e}")
        if 'conn' in locals():
            try:
                conn.rollback()
                conn.close()
            except:
                pass
        return False


def get_dbot_config() -> Dict:
    """Get DBot configuration (legacy - returns global config)"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT api_key, api_base_url FROM dbot_config ORDER BY id DESC LIMIT 1')
        result = cursor.fetchone()
        conn.close()
        
        if result:
            return {
                'api_key': result[0],
                'api_base_url': result[1] or 'https://api-bot-v1.dbotx.com'
            }
        else:
            return {}
            
    except Exception as e:
        log_error(f"Error getting DBot config: {e}")
        return {}


def get_user_dbot_config(user) -> Dict:
    """Get user-specific DBot configuration"""
    try:
        if not user or not hasattr(user, 'get_dbot_api_key'):
            return {}
        
        api_key = user.get_dbot_api_key()
        if not api_key:
            return {}
        
        return {
            'api_key': api_key,
            'api_base_url': 'https://api-bot-v1.dbotx.com',
            'wallet_id': user.get_dbot_wallet_id()
        }
    except Exception as e:
        log_error(f"Error getting user DBot config: {e}")
        return {}


def save_dbot_config(api_key: str, base_url: str = None) -> bool:
    """Save DBot configuration"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Delete existing config
        cursor.execute('DELETE FROM dbot_config')
        
        # Insert new config
        cursor.execute('''
            INSERT INTO dbot_config (api_key, api_base_url)
            VALUES (?, ?)
        ''', (api_key, base_url or 'https://api-bot-v1.dbotx.com'))
        
        conn.commit()
        conn.close()
        log_info("DBot configuration saved successfully")
        return True
        
    except Exception as e:
        log_error(f"Error saving DBot config: {e}")
        return False


def get_dbot_group_by_tier(tier: str) -> Optional[Dict]:
    """Get DBot group by tier"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # First check if table exists
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='dbot_groups'
        """)
        if not cursor.fetchone():
            log_warn("dbot_groups table does not exist")
            conn.close()
            return None
        
        cursor.execute('''
            SELECT id, tier, dbot_group_id, group_name
            FROM dbot_groups WHERE tier = ?
        ''', (tier,))
        
        result = cursor.fetchone()
        conn.close()
        
        if result:
            return {
                'id': result[0],
                'tier': result[1],
                'dbot_group_id': result[2],
                'group_name': result[3]
            }
        else:
            return None
            
    except Exception as e:
        log_error(f"Error getting DBot group by tier {tier}: {e}")
        return None


def save_dbot_group(tier: str, dbot_group_id: str, group_name: str) -> bool:
    """Save DBot group information"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO dbot_groups (tier, dbot_group_id, group_name)
            VALUES (?, ?, ?)
        ''', (tier, dbot_group_id, group_name))
        
        conn.commit()
        conn.close()
        log_info(f"DBot group saved: {group_name} ({tier}) -> {dbot_group_id}")
        return True
        
    except Exception as e:
        log_error(f"Error saving DBot group: {e}")
        return False


def initialize_dbot_groups(dbot_service) -> bool:
    """Initialize DBot groups if they don't exist"""
    # Skip automatic group creation as groupId is optional in DBot API
    # Groups can be created manually if needed
    log_info("Skipping automatic group creation - groupId is optional in DBot API")
    return True


# Removed ensure_basic_preset_exists - no pre-built presets needed


# Removed create_basic_preset_template - no pre-built presets needed


def get_all_presets(user_id: int = None) -> List[Dict]:
    """Get all DBot presets for a specific user with backward compatibility"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        placeholder = get_db_param_placeholder(conn)
        
        # First check if table exists
        if not table_exists(conn, 'dbot_presets'):
            log_warn("dbot_presets table does not exist")
            conn.close()
            return []
        
        # Check which columns exist
        columns = get_table_columns(conn, 'dbot_presets')
        
        # Build query based on available columns
        # Start with truly required columns
        required_columns = ['id', 'name', 'buy_settings_json', 'sell_settings_json']
        select_columns = []
        
        # Add columns that exist
        for col in required_columns:
            if col in columns:
                select_columns.append(col)
        
        # Add user_id if it exists
        if 'user_id' in columns:
            select_columns.append('user_id')
        
        # Add description if it exists
        if 'description' in columns:
            select_columns.append('description')
        
        # Add optional columns if they exist
        if 'use_segmented_tp' in columns:
            select_columns.append('use_segmented_tp')
        if 'preferred_tp_strategy' in columns:
            select_columns.append('preferred_tp_strategy')
        if 'base_sl_percent' in columns:
            select_columns.append('base_sl_percent')
        if 'segmented_tp_json' in columns:
            select_columns.append('segmented_tp_json')
        if 'segmented_sl_json' in columns:
            select_columns.append('segmented_sl_json')
        if 'is_active' in columns:
            select_columns.append('is_active')
        
        # Build WHERE clause with user_id filter
        where_conditions = []
        params = []
        
        if 'is_active' in columns:
            where_conditions.append(f'is_active = {placeholder}')
            params.append(True)
        
        if user_id and 'user_id' in columns:
            where_conditions.append(f'user_id = {placeholder}')
            params.append(user_id)
        
        where_clause = ' WHERE ' + ' AND '.join(where_conditions) if where_conditions else ''
        
        query = f'''
            SELECT {', '.join(select_columns)}
            FROM dbot_presets{where_clause}
            ORDER BY name
        '''
        
        cursor.execute(query, params)
        results = cursor.fetchall()
        conn.close()
        
        presets = []
        for result in results:
            # Create a mapping of column names to values
            result_dict = dict(zip(select_columns, result))
            
            buy_settings = json.loads(result_dict['buy_settings_json'])
            sell_settings = json.loads(result_dict['sell_settings_json'])
            
            # Use exact WebUI format from DBotPreset
            from core.dbot_preset import DBotPreset
            
            # Create a clean preset without hardcoded values
            preset_obj = DBotPreset()
            preset_obj.data['name'] = result_dict['name']
            preset_obj.data['buySettings'] = buy_settings
            preset_obj.data['sellSettings'] = sell_settings
            
            # Clear hardcoded values
            preset_obj.data['targetIds'] = []  # Empty - will be set when creating task
            preset_obj.data['walletId'] = 'WILL_BE_AUTO_FILLED'   # Placeholder - will be auto-filled from user settings
            preset_obj.data['dexFilter'] = ['raydium_amm', 'pump']  # Default DEX filter
            
            preset = {
                'id': result_dict['id'],
                'name': result_dict['name'],
                'description': result_dict.get('description', ''),  # Default to empty string if not available
                'buy_settings': buy_settings,
                'sell_settings': sell_settings,
                'raw_json': preset_obj.to_api_format()  # Use exact WebUI format
            }
            
            # Add optional fields with defaults using result_dict
            preset['use_segmented_tp'] = bool(result_dict.get('use_segmented_tp', False))
            preset['preferred_tp_strategy'] = result_dict.get('preferred_tp_strategy', 'conservative')
            preset['base_sl_percent'] = result_dict.get('base_sl_percent', 0.3)
            preset['is_active'] = bool(result_dict.get('is_active', True))
            
            # Handle JSON fields
            if result_dict.get('segmented_tp_json'):
                try:
                    preset['segmented_tp_config'] = json.loads(result_dict['segmented_tp_json'])
                except json.JSONDecodeError:
                    pass
                    
            if result_dict.get('segmented_sl_json'):
                try:
                    preset['segmented_sl_config'] = json.loads(result_dict['segmented_sl_json'])
                except json.JSONDecodeError:
                    pass
                
            presets.append(preset)
        
        return presets
        
    except Exception as e:
        log_error(f"Error getting DBot presets: {e}")
        return []


def save_preset(name: str, description: str, buy_settings: Dict, sell_settings: Dict, user_id: int = None) -> Optional[int]:
    """Save a new preset"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        placeholder = get_db_param_placeholder(conn)
        is_postgresql = hasattr(conn, 'server_version')
        
        # Check if user_id column exists
        columns = get_table_columns(conn, 'dbot_presets')
        
        preset_id = None
        
        if 'user_id' in columns and user_id:
            if is_postgresql:
                cursor.execute(f'''
                    INSERT INTO dbot_presets (user_id, name, description, buy_settings_json, sell_settings_json)
                    VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
                    RETURNING id
                ''', (user_id, name, description, json.dumps(buy_settings), json.dumps(sell_settings)))
                preset_id = cursor.fetchone()[0]
            else:
                cursor.execute(f'''
                    INSERT INTO dbot_presets (user_id, name, description, buy_settings_json, sell_settings_json)
                    VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
                ''', (user_id, name, description, json.dumps(buy_settings), json.dumps(sell_settings)))
                preset_id = cursor.lastrowid
        else:
            if is_postgresql:
                cursor.execute(f'''
                    INSERT INTO dbot_presets (name, description, buy_settings_json, sell_settings_json)
                    VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder})
                    RETURNING id
                ''', (name, description, json.dumps(buy_settings), json.dumps(sell_settings)))
                preset_id = cursor.fetchone()[0]
            else:
                cursor.execute(f'''
                    INSERT INTO dbot_presets (name, description, buy_settings_json, sell_settings_json)
                    VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder})
                ''', (name, description, json.dumps(buy_settings), json.dumps(sell_settings)))
                preset_id = cursor.lastrowid
        
        conn.commit()
        conn.close()
        
        log_info(f"DBot preset saved: {name} (ID: {preset_id})")
        return preset_id
        
    except Exception as e:
        log_error(f"Error saving DBot preset: {e}")
        return None


def get_preset_by_name(name: str, user_id: int = None) -> Optional[Dict]:
    """Get preset by name with backward compatibility and user filtering"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        placeholder = get_db_param_placeholder(conn)
        
        # Check which columns exist
        columns = get_table_columns(conn, 'dbot_presets')
        
        # Build query based on available columns
        # Start with truly required columns
        required_columns = ['id', 'name', 'buy_settings_json', 'sell_settings_json']
        select_columns = []
        
        # Add columns that exist
        for col in required_columns:
            if col in columns:
                select_columns.append(col)
        
        # Add user_id if it exists
        if 'user_id' in columns:
            select_columns.append('user_id')
        
        # Add description if it exists
        if 'description' in columns:
            select_columns.append('description')
        
        # Add optional columns if they exist
        if 'use_segmented_tp' in columns:
            select_columns.append('use_segmented_tp')
        if 'preferred_tp_strategy' in columns:
            select_columns.append('preferred_tp_strategy')
        if 'base_sl_percent' in columns:
            select_columns.append('base_sl_percent')
        if 'segmented_tp_json' in columns:
            select_columns.append('segmented_tp_json')
        if 'segmented_sl_json' in columns:
            select_columns.append('segmented_sl_json')
        
        # Build WHERE clause
        where_conditions = [f'name = {placeholder}']
        params = [name]
        
        if 'is_active' in columns:
            where_conditions.append(f'is_active = {placeholder}')
            params.append(True)
        
        if user_id and 'user_id' in columns:
            where_conditions.append(f'user_id = {placeholder}')
            params.append(user_id)
        
        where_clause = ' WHERE ' + ' AND '.join(where_conditions)
        
        query = f'''
            SELECT {', '.join(select_columns)}
            FROM dbot_presets{where_clause}
        '''
        
        cursor.execute(query, params)
        result = cursor.fetchone()
        conn.close()
        
        if result:
            # Create a mapping of column names to values
            result_dict = dict(zip(select_columns, result))
            
            buy_settings = json.loads(result_dict['buy_settings_json'])
            sell_settings = json.loads(result_dict['sell_settings_json'])
            
            # Use exact WebUI format from DBotPreset
            from core.dbot_preset import DBotPreset
            
            # Create a clean preset without hardcoded values
            preset_obj = DBotPreset()
            preset_obj.data['name'] = result_dict['name']
            preset_obj.data['buySettings'] = buy_settings
            preset_obj.data['sellSettings'] = sell_settings
            
            # Clear hardcoded values
            preset_obj.data['targetIds'] = []  # Empty - will be set when creating task
            preset_obj.data['walletId'] = 'WILL_BE_AUTO_FILLED'   # Placeholder - will be auto-filled from user settings
            preset_obj.data['dexFilter'] = ['raydium_amm', 'pump']  # Default DEX filter
            
            preset = {
                'id': result_dict['id'],
                'name': result_dict['name'],
                'description': result_dict.get('description', ''),  # Default to empty string if not available
                'buy_settings': buy_settings,
                'sell_settings': sell_settings,
                'buy_settings_json': result_dict['buy_settings_json'],
                'sell_settings_json': result_dict['sell_settings_json'],
                'raw_json': preset_obj.to_api_format()  # Use exact WebUI format
            }
            
            # Add optional fields with defaults using result_dict
            preset['use_segmented_tp'] = bool(result_dict.get('use_segmented_tp', False))
            preset['preferred_tp_strategy'] = result_dict.get('preferred_tp_strategy', 'conservative')
            preset['base_sl_percent'] = result_dict.get('base_sl_percent', 0.3)
            
            # Handle JSON fields
            if result_dict.get('segmented_tp_json'):
                try:
                    preset['segmented_tp_config'] = json.loads(result_dict['segmented_tp_json'])
                except json.JSONDecodeError:
                    pass
                    
            if result_dict.get('segmented_sl_json'):
                try:
                    preset['segmented_sl_config'] = json.loads(result_dict['segmented_sl_json'])
                except json.JSONDecodeError:
                    pass
                
            return preset
        else:
            return None
            
    except Exception as e:
        log_error(f"Error getting preset by name {name}: {e}")
        return None


def validate_preset_settings(buy_settings: Dict, sell_settings: Dict) -> bool:
    """Validate preset settings format according to DBot API"""
    try:
        # Check required buy settings fields
        required_buy_fields = [
            'enabled', 'buyAmountType', 'maxBuyAmountUI', 'maxSlippage',
            'concurrentNodes', 'retries'
        ]
        
        for field in required_buy_fields:
            if field not in buy_settings:
                log_error(f"Missing required buy setting: {field}")
                return False
        
        # Check required sell settings fields
        required_sell_fields = [
            'enabled', 'mode', 'sellAmountType'
        ]
        
        for field in required_sell_fields:
            if field not in sell_settings:
                log_error(f"Missing required sell setting: {field}")
                return False
        
        # Validate specific field values
        if buy_settings['buyAmountType'] not in ['fixed_amount', 'fixed_ratio', 'follow_amount']:
            log_error(f"Invalid buyAmountType: {buy_settings['buyAmountType']}")
            return False
        
        if sell_settings['mode'] not in ['mixed', 'only_copy', 'only_pnl']:
            log_error(f"Invalid sell mode: {sell_settings['mode']}")
            return False
        
        if sell_settings['sellAmountType'] not in ['all', 'follow_ratio', 'x_target_ratio']:
            log_error(f"Invalid sellAmountType: {sell_settings['sellAmountType']}")
            return False
        
        return True
        
    except Exception as e:
        log_error(f"Error validating preset settings: {e}")
        return False


def generate_task_name(wallet_analysis: Dict) -> str:
    """Generate task name in format: winrate-ROI-medianROI-score"""
    try:
        # Use correct field names from wallet analysis
        winrate = int(wallet_analysis.get('win_rate', wallet_analysis.get('winrate', 0)) or 0)
        roi = int(wallet_analysis.get('overall_roi', 0) or 0)
        median_roi = int(wallet_analysis.get('median_roi', wallet_analysis.get('median_trade_roi', 0)) or 0)
        score = int(wallet_analysis.get('copy_score', wallet_analysis.get('copyability_score', 0)) or 0)
        
        return f"{winrate}-{roi}-{median_roi}-{score}"
        
    except Exception as e:
        log_error(f"Error generating task name: {e}")
        return f"WHAD-Task-{wallet_analysis.get('wallet_address', 'Unknown')[:8]}"


def build_dbot_task_config(
    wallet_address: str,
    preset_name: str,
    group_tier: str,
    tp_strategy: str,
    user_wallet_id: str,
    wallet_analysis: Dict,
    group_id: Optional[str] = None
) -> Optional[Dict]:
    """Build complete DBot task configuration using new preset system"""
    try:
        # Get preset from database
        preset_data = get_preset_by_name(preset_name)
        if not preset_data:
            log_error(f"Preset {preset_name} not found")
            return None
        
        # Create DBotPreset instance
        preset = DBotPreset()
        
        # Load preset data based on format
        if 'buy_settings' in preset_data:
            # New format
            preset.data['buySettings'] = preset_data['buy_settings']
            preset.data['sellSettings'] = preset_data['sell_settings']
        else:
            # Legacy format
            preset.data['buySettings'] = json.loads(preset_data.get('buy_settings_json', '{}'))
            preset.data['sellSettings'] = json.loads(preset_data.get('sell_settings_json', '{}'))
        
        # Generate task name with numbers only (wr-roi-mroi-score)
        # Use correct field names from wallet analysis with better formatting
        # Handle None values properly to avoid TypeError
        winrate = int(wallet_analysis.get('win_rate', wallet_analysis.get('winrate', 0)) or 0)
        roi = int(wallet_analysis.get('overall_roi', 0) or 0)
        median_roi = int(wallet_analysis.get('median_roi', 0) or 0)
        score = int(wallet_analysis.get('copy_score', wallet_analysis.get('copyability_score', 0)) or 0)
        
        # Add timestamp suffix if no wallet analysis available
        # Check each value individually to avoid NoneType comparison
        if not wallet_analysis or (
            (winrate or 0) == 0 and 
            (roi or 0) == 0 and 
            (median_roi or 0) == 0 and 
            (score or 0) == 0
        ):
            import time
            timestamp = int(time.time() % 10000)  # Last 4 digits of timestamp
            task_name = f"{winrate}-{roi}-{median_roi}-{score}-{timestamp}"
        else:
            task_name = f"{winrate}-{roi}-{median_roi}-{score}"
        
        # Set task-specific data
        preset.set_basic_info(task_name, enabled=True)
        preset.set_targets([wallet_address], [])
        # Ensure wallet ID is provided
        if not user_wallet_id:
            log_error("No wallet ID provided for DBot task")
            return None
        
        preset.set_ids(wallet_id=user_wallet_id, group_id=group_id)
        
        # Get the final configuration
        config = preset.to_api_format()
        
        # Apply TP strategy (including segmented TP if available)
        if tp_strategy and wallet_analysis:
            apply_tp_strategy(config, tp_strategy, wallet_analysis, preset_data)
        
        # Validate the config before returning
        is_valid, errors = validate_dbot_task_config(config)
        if not is_valid:
            log_error(f"Invalid DBot task config: {errors}")
            return None
        
        log_info(f"Built DBot task config: {task_name} for {wallet_address[:8]}...")
        return config
        
    except Exception as e:
        log_error(f"Error building DBot task config: {e}")
        return None


def apply_tp_strategy(config: Dict, tp_strategy: str, wallet_analysis: Dict, preset: Dict = None):
    """Apply TP strategy to configuration - always use segmented TP, no SL"""
    try:
        if tp_strategy == "no_tp":
            config["sellSettings"]["mode"] = "only_copy"
            # Remove all TP/SL settings
            config["sellSettings"].pop("stopEarnPercent", None)
            config["sellSettings"].pop("stopLossPercent", None)
            config["sellSettings"].pop("stopEarnGroup", None)
            config["sellSettings"].pop("stopLossGroup", None)
            log_info("Applied no TP strategy - copy only mode")
            return
        
        # Always use segmented TP from wallet analysis
        tp_recommendations = wallet_analysis.get('tp_recommendations', {})
        if tp_recommendations and tp_strategy in tp_recommendations:
            # Apply segmented TP based on selected strategy
            log_info(f"Using wallet-specific {tp_strategy} TP recommendations")
            apply_segmented_tp_strategy_direct(config, tp_strategy, wallet_analysis)
        else:
            # If no wallet analysis, create default segmented TP
            log_info("No wallet analysis available, using default segmented TP")
            apply_default_segmented_tp(config, tp_strategy)
        
        # Always remove stop loss settings
        config["sellSettings"].pop("stopLossPercent", None)
        config["sellSettings"].pop("stopLossGroup", None)
                
    except Exception as e:
        log_error(f"Error applying TP strategy: {e}")


def apply_segmented_tp_strategy_direct(config: Dict, tp_strategy: str, wallet_analysis: Dict):
    """Apply segmented TP directly based on selected strategy - no SL"""
    try:
        tp_recommendations = wallet_analysis.get('tp_recommendations', {})
        
        if not tp_recommendations or tp_strategy not in tp_recommendations:
            log_warn(f"No {tp_strategy} TP recommendations in wallet analysis")
            return
        
        # Build stopEarnGroup from WHAD's TPs for the selected strategy
        stop_earn_group = build_segmented_tp_config(tp_recommendations, tp_strategy)
        
        if stop_earn_group:
            # Apply to config
            config["sellSettings"]["stopEarnGroup"] = stop_earn_group
            config["sellSettings"]["mode"] = "mixed"
            
            # Remove single TP/SL settings to avoid conflicts
            config["sellSettings"].pop("stopEarnPercent", None)
            config["sellSettings"].pop("stopLossPercent", None)
            config["sellSettings"].pop("stopLossGroup", None)
            
            log_info(f"Applied segmented {tp_strategy} TP strategy: {len(stop_earn_group)} TP levels")
        else:
            log_warn(f"Failed to build segmented TP config for {tp_strategy}")
            
    except Exception as e:
        log_error(f"Error applying segmented TP strategy: {e}")


def apply_default_segmented_tp(config: Dict, tp_strategy: str):
    """Apply default segmented TP when no wallet analysis available - no SL"""
    try:
        # Default segmented TP based on strategy
        if tp_strategy == 'conservative':
            stop_earn_group = [
                {"pricePercent": 0.2, "amountPercent": 0.2},
                {"pricePercent": 0.5, "amountPercent": 0.2},
                {"pricePercent": 0.8, "amountPercent": 0.2},
                {"pricePercent": 1.2, "amountPercent": 0.2},
                {"pricePercent": 1.8, "amountPercent": 0.1},
                {"pricePercent": 2.5, "amountPercent": 0.1}
            ]
        elif tp_strategy == 'balanced':
            stop_earn_group = [
                {"pricePercent": 0.3, "amountPercent": 0.15},
                {"pricePercent": 0.6, "amountPercent": 0.15},
                {"pricePercent": 1.0, "amountPercent": 0.2},
                {"pricePercent": 1.5, "amountPercent": 0.2},
                {"pricePercent": 2.0, "amountPercent": 0.15},
                {"pricePercent": 3.0, "amountPercent": 0.15}
            ]
        else:  # dynamic/aggressive
            stop_earn_group = [
                {"pricePercent": 0.5, "amountPercent": 0.1},
                {"pricePercent": 1.0, "amountPercent": 0.15},
                {"pricePercent": 2.0, "amountPercent": 0.2},
                {"pricePercent": 3.0, "amountPercent": 0.2},
                {"pricePercent": 5.0, "amountPercent": 0.2},
                {"pricePercent": 10.0, "amountPercent": 0.15}
            ]
        
        # Apply to config
        config["sellSettings"]["stopEarnGroup"] = stop_earn_group
        config["sellSettings"]["mode"] = "mixed"
        
        # Remove single TP/SL settings
        config["sellSettings"].pop("stopEarnPercent", None)
        config["sellSettings"].pop("stopLossPercent", None)
        config["sellSettings"].pop("stopLossGroup", None)
        
        log_info(f"Applied default segmented {tp_strategy} TP: {len(stop_earn_group)} levels")
        
    except Exception as e:
        log_error(f"Error applying default segmented TP: {e}")


def apply_single_tp_strategy(config: Dict, tp_strategy: str, wallet_analysis: Dict):
    """Apply traditional single-level TP strategy"""
    try:
        # Use existing TP recommendations from WHAD analysis
        tp_recommendations = wallet_analysis.get('tp_recommendations', {})
        selected_tp = tp_recommendations.get(tp_strategy, {})
        
        if selected_tp:
            # Extract first TP level
            tp_levels = selected_tp.get('formatted_tps', [])
            if tp_levels:
                tp_value = tp_levels[0]
                if isinstance(tp_value, str) and '→' in tp_value:
                    # Parse "+120% → 20%" format
                    profit_part = tp_value.split('→')[0].strip()
                    tp_percent = float(profit_part.replace('+', '').replace('%', '')) / 100
                    config["sellSettings"]["stopEarnPercent"] = tp_percent
                    config["sellSettings"]["stopLossPercent"] = 0.3  # Default 30% SL
                    config["sellSettings"]["mode"] = "mixed"
                    log_info(f"Applied {tp_strategy} single TP strategy: {tp_value} TP, 30% SL")
                else:
                    log_warn(f"Invalid TP format: {tp_value}")
            else:
                log_warn(f"No TP levels found for {tp_strategy} strategy")
        else:
            log_warn(f"No TP recommendations found for {tp_strategy} strategy")
            
    except Exception as e:
        log_error(f"Error applying single TP strategy: {e}")


def save_copy_task(
    user_id: int,
    wallet_address: str,
    preset_name: str,
    group_tier: str,
    tp_strategy: str,
    dbot_task_id: str,
    task_name: str
) -> Optional[int]:
    """Save copy task to database"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        placeholder = get_db_param_placeholder(conn)
        is_postgresql = hasattr(conn, 'server_version')
        
        task_id = None
        
        if is_postgresql:
            cursor.execute(f'''
                INSERT INTO dbot_copy_tasks 
                (user_id, wallet_address, preset_name, group_tier, tp_strategy, dbot_task_id, task_name)
                VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
                RETURNING id
            ''', (user_id, wallet_address, preset_name, group_tier, tp_strategy, dbot_task_id, task_name))
            task_id = cursor.fetchone()[0]
        else:
            cursor.execute(f'''
                INSERT INTO dbot_copy_tasks 
                (user_id, wallet_address, preset_name, group_tier, tp_strategy, dbot_task_id, task_name)
                VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
            ''', (user_id, wallet_address, preset_name, group_tier, tp_strategy, dbot_task_id, task_name))
            task_id = cursor.lastrowid
        
        conn.commit()
        conn.close()
        
        log_info(f"Copy task saved: {task_name} (ID: {task_id})")
        return task_id
        
    except Exception as e:
        log_error(f"Error saving copy task: {e}")
        return None


def get_user_copy_tasks(user_id: int) -> List[Dict]:
    """Get all copy tasks for a user"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        placeholder = get_db_param_placeholder(conn)
        
        cursor.execute(f'''
            SELECT id, wallet_address, preset_name, group_tier, tp_strategy,
                   dbot_task_id, task_name, status, created_at
            FROM dbot_copy_tasks
            WHERE user_id = {placeholder}
            ORDER BY created_at DESC
        ''', (user_id,))
        
        results = cursor.fetchall()
        conn.close()
        
        tasks = []
        for result in results:
            tasks.append({
                'id': result[0],
                'wallet_address': result[1],
                'preset_name': result[2],
                'group_tier': result[3],
                'tp_strategy': result[4],
                'dbot_task_id': result[5],
                'task_name': result[6],
                'status': result[7],
                'created_at': result[8]
            })
        
        return tasks
        
    except Exception as e:
        log_error(f"Error getting user copy tasks: {e}")
        return []


# Removed create_default_presets - no pre-built presets needed


def _create_default_presets_old():
    """Legacy preset creation - kept for reference"""
    default_presets = [
        {
            "name": "Conservative",
            "description": "Low risk, small positions, safe settings",
            "raw_json": {
                "buySettings": {
                    "enabled": True,
                    "buyAmountType": "fixed_amount",
                    "maxBuyAmountUI": "0.05",
                    "maxSlippage": 0.03,
                    "skipHoneyPot": True,
                    "skipFreezableToken": True,
                    "skipMintableToken": True,
                    "minTokenMCUSD": 100000,
                    "maxTokenMCUSD": 10000000,
                    "concurrentNodes": 1,
                    "retries": 1
                },
                "sellSettings": {
                    "enabled": True,
                    "mode": "mixed",
                    "sellAmountType": "all",
                    "sellSpeedType": "accurate",
                    "stopEarnPercent": 0.5,
                    "stopLossPercent": 0.2
                }
            }
        },
        {
            "name": "Balanced",
            "description": "Moderate risk preset",
            "raw_json": {
                "buySettings": {
                    "enabled": True,
                    "buyAmountType": "fixed_amount",
                    "maxBuyAmountUI": "0.1",
                    "maxSlippage": 0.05,
                    "skipHoneyPot": True,
                    "skipFreezableToken": True,
                    "minTokenMCUSD": 50000,
                    "maxTokenMCUSD": 50000000,
                    "concurrentNodes": 2,
                    "retries": 2
                },
                "sellSettings": {
                    "enabled": True,
                    "mode": "mixed",
                    "sellAmountType": "all",
                    "sellSpeedType": "accurate",
                    "stopEarnPercent": 1.0,
                    "stopLossPercent": 0.3
                }
            }
        },
        {
            "name": "Segmented TP Conservative",
            "description": "Uses 6-level segmented TPs from wallet analysis (Conservative)",
            "use_segmented_tp": True,
            "preferred_tp_strategy": "conservative",
            "raw_json": {
                "buySettings": {
                    "enabled": True,
                    "buyAmountType": "fixed_amount",
                    "maxBuyAmountUI": "0.08",
                    "buyRatio": 0,
                    "maxBalanceUI": "2.0",
                    "reservedAmountUI": "0.1",
                    "targetMinAmountUI": "0.01",
                    "targetMaxAmountUI": "1.0",
                    "minTokenMCUSD": 150000,
                    "maxTokenMCUSD": 5000000,
                    "maxBuyTax": 0.05,
                    "maxSellTax": 0.05,
                    "customFeeAndTip": False,
                    "jitoEnabled": True,
                    "jitoTip": "0.001",
                    "priorityFee": "",
                    "maxSlippage": 0.03,
                    "skipFreezableToken": True,
                    "skipMintableToken": True,
                    "skipDelegatedToken": True,
                    "skipNotOpensource": True,
                    "skipHoneyPot": True,
                    "skipTargetIncreasePosition": False,
                    "minBurnedLp": 0.8,
                    "minLpUsd": 10000,
                    "minTokenAgeMs": 300000,
                    "maxTokenAgeMs": 86400000,
                    "maxTopHoldPercent": 0.15,
                    "maxBuyTimesPerToken": 2,
                    "maxBuyAmountPerToken": "0.2",
                    "buyExist": False,
                    "buyOncePerWallet": True,
                    "concurrentNodes": 1,
                    "retries": 2
                },
                "sellSettings": {
                    "enabled": True,
                    "mode": "mixed",
                    "sellAmountType": "all",
                    "sellSpeedType": "accurate",
                    "pnlOrderExpireDelta": 7200000,
                    "pnlOrderExpireExecute": True,
                    "pnlOrderUseMidPrice": True,
                    "sellMode": "smart",
                    "migrateSellPercent": 0.0,
                    "minDevSellPercent": 0.1,
                    "devSellPercent": 0.5
                }
            }
        },
        {
            "name": "Segmented TP Dynamic",
            "description": "Uses 6-level segmented TPs from wallet analysis (Dynamic/Aggressive)",
            "use_segmented_tp": True,
            "preferred_tp_strategy": "dynamic",
            "raw_json": {
                "buySettings": {
                    "enabled": True,
                    "buyAmountType": "follow_amount",
                    "maxBuyAmountUI": "0.3",
                    "buyRatio": 0.8,
                    "maxBalanceUI": "5.0",
                    "reservedAmountUI": "0.2",
                    "targetMinAmountUI": "0.05",
                    "targetMaxAmountUI": "2.0",
                    "minTokenMCUSD": 25000,
                    "maxTokenMCUSD": 2000000,
                    "maxBuyTax": 0.1,
                    "maxSellTax": 0.1,
                    "customFeeAndTip": True,
                    "jitoEnabled": True,
                    "jitoTip": "0.005",
                    "priorityFee": "0.001",
                    "maxSlippage": 0.12,
                    "skipFreezableToken": False,
                    "skipMintableToken": False,
                    "skipDelegatedToken": False,
                    "skipNotOpensource": False,
                    "skipHoneyPot": False,
                    "skipTargetIncreasePosition": False,
                    "minBurnedLp": 0.6,
                    "minLpUsd": 5000,
                    "minTokenAgeMs": 60000,
                    "maxTokenAgeMs": 3600000,
                    "maxTopHoldPercent": 0.25,
                    "maxBuyTimesPerToken": 5,
                    "maxBuyAmountPerToken": "1.0",
                    "buyExist": True,
                    "buyOncePerWallet": False,
                    "concurrentNodes": 3,
                    "retries": 3
                },
                "sellSettings": {
                    "enabled": True,
                    "mode": "mixed",
                    "sellAmountType": "follow_ratio",
                    "xTargetRatio": 0.7,
                    "sellSpeedType": "fast",
                    "pnlOrderExpireDelta": 14400000,
                    "pnlOrderExpireExecute": False,
                    "pnlOrderUseMidPrice": False,
                    "sellMode": "normal",
                    "migrateSellPercent": 0.2,
                    "minDevSellPercent": 0.05,
                    "devSellPercent": 0.3
                }
            }
        },
        {
            "name": "Sniper",
            "description": "Quick in/out trades with tight stop losses and fast TPs",
            "use_segmented_tp": True,
            "preferred_tp_strategy": "conservative",
            "base_sl_percent": 0.15,
            "raw_json": {
                "buySettings": {
                    "enabled": True,
                    "buyAmountType": "fixed_amount",
                    "maxBuyAmountUI": "0.2",
                    "buyRatio": 0,
                    "maxBalanceUI": "1.0",
                    "reservedAmountUI": "0.5",
                    "targetMinAmountUI": "0.1",
                    "targetMaxAmountUI": "0.5",
                    "minTokenMCUSD": 10000,
                    "maxTokenMCUSD": 500000,
                    "maxBuyTax": 0.02,
                    "maxSellTax": 0.02,
                    "customFeeAndTip": True,
                    "jitoEnabled": True,
                    "jitoTip": "0.01",
                    "priorityFee": "0.005",
                    "maxSlippage": 0.15,
                    "skipFreezableToken": True,
                    "skipMintableToken": True,
                    "skipDelegatedToken": True,
                    "skipNotOpensource": False,
                    "skipHoneyPot": True,
                    "skipTargetIncreasePosition": True,
                    "minBurnedLp": 0.9,
                    "minLpUsd": 2000,
                    "minTokenAgeMs": 30000,
                    "maxTokenAgeMs": 600000,
                    "maxTopHoldPercent": 0.1,
                    "maxBuyTimesPerToken": 1,
                    "maxBuyAmountPerToken": "0.2",
                    "buyExist": False,
                    "buyOncePerWallet": True,
                    "concurrentNodes": 5,
                    "retries": 1
                },
                "sellSettings": {
                    "enabled": True,
                    "mode": "mixed",
                    "sellAmountType": "all",
                    "sellSpeedType": "turbo",
                    "pnlOrderExpireDelta": 1800000,
                    "pnlOrderExpireExecute": True,
                    "pnlOrderUseMidPrice": False,
                    "sellMode": "smart",
                    "migrateSellPercent": 0.0,
                    "minDevSellPercent": 0.01,
                    "devSellPercent": 0.9
                }
            }
        },
        {
            "name": "Diamond Hands",
            "description": "Long-term hold strategy with high TPs and wide stop losses",
            "use_segmented_tp": True,
            "preferred_tp_strategy": "dynamic",
            "base_sl_percent": 0.5,
            "raw_json": {
                "buySettings": {
                    "enabled": True,
                    "buyAmountType": "fixed_amount",
                    "maxBuyAmountUI": "0.5",
                    "buyRatio": 0,
                    "maxBalanceUI": "10.0",
                    "reservedAmountUI": "1.0",
                    "targetMinAmountUI": "0.1",
                    "targetMaxAmountUI": "5.0",
                    "minTokenMCUSD": 500000,
                    "maxTokenMCUSD": 100000000,
                    "maxBuyTax": 0.15,
                    "maxSellTax": 0.15,
                    "customFeeAndTip": False,
                    "jitoEnabled": True,
                    "jitoTip": "0.002",
                    "priorityFee": "",
                    "maxSlippage": 0.08,
                    "skipFreezableToken": True,
                    "skipMintableToken": True,
                    "skipDelegatedToken": False,
                    "skipNotOpensource": False,
                    "skipHoneyPot": True,
                    "skipTargetIncreasePosition": False,
                    "minBurnedLp": 0.95,
                    "minLpUsd": 50000,
                    "minTokenAgeMs": 3600000,
                    "maxTokenAgeMs": 0,
                    "maxTopHoldPercent": 0.2,
                    "maxBuyTimesPerToken": 3,
                    "maxBuyAmountPerToken": "2.0",
                    "buyExist": True,
                    "buyOncePerWallet": False,
                    "concurrentNodes": 1,
                    "retries": 3
                },
                "sellSettings": {
                    "enabled": True,
                    "mode": "only_pnl",
                    "sellAmountType": "percent",
                    "sellPercent": 0.1,
                    "sellSpeedType": "accurate",
                    "pnlOrderExpireDelta": 86400000,
                    "pnlOrderExpireExecute": False,
                    "pnlOrderUseMidPrice": True,
                    "sellMode": "normal",
                    "migrateSellPercent": 1.0,
                    "minDevSellPercent": 0.3,
                    "devSellPercent": 0.1
                }
            }
        },
        {
            "name": "Volume Hunter",
            "description": "Targets high volume launches with quick exits",
            "use_segmented_tp": False,
            "raw_json": {
                "buySettings": {
                    "enabled": True,
                    "buyAmountType": "fixed_amount",
                    "maxBuyAmountUI": "0.15",
                    "buyRatio": 0,
                    "maxBalanceUI": "2.0",
                    "reservedAmountUI": "0.3",
                    "targetMinAmountUI": "0.05",
                    "targetMaxAmountUI": "1.0",
                    "minTokenMCUSD": 5000,
                    "maxTokenMCUSD": 100000,
                    "maxBuyTax": 0.05,
                    "maxSellTax": 0.05,
                    "customFeeAndTip": True,
                    "jitoEnabled": True,
                    "jitoTip": "0.008",
                    "priorityFee": "0.003",
                    "maxSlippage": 0.2,
                    "skipFreezableToken": False,
                    "skipMintableToken": False,
                    "skipDelegatedToken": False,
                    "skipNotOpensource": False,
                    "skipHoneyPot": False,
                    "skipTargetIncreasePosition": False,
                    "minBurnedLp": 0.5,
                    "minLpUsd": 1000,
                    "minTokenAgeMs": 0,
                    "maxTokenAgeMs": 300000,
                    "maxTopHoldPercent": 0.5,
                    "maxBuyTimesPerToken": 2,
                    "maxBuyAmountPerToken": "0.3",
                    "buyExist": False,
                    "buyOncePerWallet": False,
                    "concurrentNodes": 10,
                    "retries": 2
                },
                "sellSettings": {
                    "enabled": True,
                    "mode": "mixed",
                    "sellAmountType": "all",
                    "sellSpeedType": "turbo",
                    "stopEarnPercent": 0.3,
                    "stopLossPercent": 0.15,
                    "pnlOrderExpireDelta": 600000,
                    "pnlOrderExpireExecute": True,
                    "pnlOrderUseMidPrice": False,
                    "sellMode": "smart",
                    "migrateSellPercent": 0.0,
                    "minDevSellPercent": 0.01,
                    "devSellPercent": 0.8
                }
            }
        },
        {
            "name": "Smart DCA",
            "description": "Dollar cost averaging with increasing position sizes",
            "use_segmented_tp": True,
            "preferred_tp_strategy": "conservative",
            "base_sl_percent": 0.4,
            "raw_json": {
                "buySettings": {
                    "enabled": True,
                    "buyAmountType": "fixed_amount",
                    "maxBuyAmountUI": "0.1",
                    "buyRatio": 0,
                    "maxBalanceUI": "3.0",
                    "reservedAmountUI": "0.5",
                    "targetMinAmountUI": "0.02",
                    "targetMaxAmountUI": "0.5",
                    "minTokenMCUSD": 100000,
                    "maxTokenMCUSD": 10000000,
                    "maxBuyTax": 0.08,
                    "maxSellTax": 0.08,
                    "customFeeAndTip": False,
                    "jitoEnabled": True,
                    "jitoTip": "0.002",
                    "priorityFee": "",
                    "maxSlippage": 0.05,
                    "skipFreezableToken": True,
                    "skipMintableToken": True,
                    "skipDelegatedToken": True,
                    "skipNotOpensource": True,
                    "skipHoneyPot": True,
                    "skipTargetIncreasePosition": False,
                    "minBurnedLp": 0.8,
                    "minLpUsd": 20000,
                    "minTokenAgeMs": 1800000,
                    "maxTokenAgeMs": 0,
                    "maxTopHoldPercent": 0.15,
                    "maxBuyTimesPerToken": 10,
                    "maxBuyAmountPerToken": "1.0",
                    "buyExist": True,
                    "buyOncePerWallet": False,
                    "concurrentNodes": 2,
                    "retries": 2
                },
                "sellSettings": {
                    "enabled": True,
                    "mode": "mixed",
                    "sellAmountType": "percent",
                    "sellPercent": 0.2,
                    "sellSpeedType": "accurate",
                    "pnlOrderExpireDelta": 7200000,
                    "pnlOrderExpireExecute": False,
                    "pnlOrderUseMidPrice": True,
                    "sellMode": "smart",
                    "migrateSellPercent": 0.5,
                    "minDevSellPercent": 0.1,
                    "devSellPercent": 0.3
                }
            }
        },
        {
            "name": "Whale Follower",
            "description": "Follows large wallet movements with proportional sizing",
            "use_segmented_tp": True,
            "preferred_tp_strategy": "dynamic",
            "base_sl_percent": 0.35,
            "raw_json": {
                "buySettings": {
                    "enabled": True,
                    "buyAmountType": "follow_ratio",
                    "maxBuyAmountUI": "1.0",
                    "buyRatio": 1.0,
                    "maxBalanceUI": "20.0",
                    "reservedAmountUI": "2.0",
                    "targetMinAmountUI": "0.5",
                    "targetMaxAmountUI": "10.0",
                    "minTokenMCUSD": 1000000,
                    "maxTokenMCUSD": 0,
                    "maxBuyTax": 0.1,
                    "maxSellTax": 0.1,
                    "customFeeAndTip": True,
                    "jitoEnabled": True,
                    "jitoTip": "0.005",
                    "priorityFee": "0.002",
                    "maxSlippage": 0.1,
                    "skipFreezableToken": True,
                    "skipMintableToken": True,
                    "skipDelegatedToken": False,
                    "skipNotOpensource": False,
                    "skipHoneyPot": True,
                    "skipTargetIncreasePosition": False,
                    "minBurnedLp": 0.85,
                    "minLpUsd": 100000,
                    "minTokenAgeMs": 7200000,
                    "maxTokenAgeMs": 0,
                    "maxTopHoldPercent": 0.3,
                    "maxBuyTimesPerToken": 5,
                    "maxBuyAmountPerToken": "5.0",
                    "buyExist": True,
                    "buyOncePerWallet": False,
                    "concurrentNodes": 3,
                    "retries": 3
                },
                "sellSettings": {
                    "enabled": True,
                    "mode": "mixed",
                    "sellAmountType": "follow_ratio",
                    "xTargetRatio": 1.0,
                    "sellSpeedType": "accurate",
                    "pnlOrderExpireDelta": 14400000,
                    "pnlOrderExpireExecute": False,
                    "pnlOrderUseMidPrice": True,
                    "sellMode": "smart",
                    "migrateSellPercent": 0.8,
                    "minDevSellPercent": 0.2,
                    "devSellPercent": 0.2
                }
            }
        }
    ]
    
    try:
        for preset in default_presets:
            existing = get_preset_by_name(preset["name"])
            if not existing:
                # Save as raw JSON preset
                save_enhanced_preset(
                    name=preset["name"],
                    description=preset["description"],
                    buy_settings=preset["raw_json"]["buySettings"],
                    sell_settings=preset["raw_json"]["sellSettings"],
                    use_segmented_tp=preset.get("use_segmented_tp", False),
                    preferred_tp_strategy=preset.get("preferred_tp_strategy", "conservative"),
                    base_sl_percent=0.3  # Default base SL
                )
                log_info(f"Created default preset: {preset['name']}")
            else:
                log_info(f"Default preset already exists: {preset['name']}")
        
        return True
        
    except Exception as e:
        log_error(f"Error creating default presets: {e}")
        return False

def delete_preset(preset_id: int, user_id: int = None) -> bool:
    """Delete a preset by ID with ownership validation"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        placeholder = get_db_param_placeholder(conn)
        
        # Check if user_id column exists
        columns = get_table_columns(conn, 'dbot_presets')
        
        if 'user_id' in columns and user_id:
            # Delete only if owned by user
            cursor.execute(f"DELETE FROM dbot_presets WHERE id = {placeholder} AND user_id = {placeholder}", (preset_id, user_id))
        else:
            # Backward compatibility - no ownership check
            cursor.execute(f"DELETE FROM dbot_presets WHERE id = {placeholder}", (preset_id,))
        
        conn.commit()
        deleted = cursor.rowcount > 0
        
        if deleted:
            log_info(f"Successfully deleted preset {preset_id}")
        else:
            log_warn(f"No preset deleted - either doesn't exist or not owned by user")
        
        return deleted
        
    except Exception as e:
        log_error(f"Error deleting preset {preset_id}: {e}")
        return False
    finally:
        if conn:
            conn.close()


def update_preset(preset_id: int, name: str, description: str, buy_settings: Dict, 
                 sell_settings: Dict, use_segmented_tp: bool = False, 
                 preferred_tp_strategy: str = 'conservative', user_id: int = None) -> bool:
    """Update an existing preset with ownership validation"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        placeholder = get_db_param_placeholder(conn)
        
        # Check if user_id column exists
        columns = get_table_columns(conn, 'dbot_presets')
        
        # Use the provided settings directly - no defaults needed
        # Users create their own presets with their desired settings
        
        # Log the update
        log_info(f"Updating preset {preset_id} with name: {name}")
        log_info(f"Buy settings keys: {list(buy_settings.keys())}")
        log_info(f"Sell settings keys: {list(sell_settings.keys())}")
        
        if 'user_id' in columns and user_id:
            # Update only if owned by user
            cursor.execute(f'''
                UPDATE dbot_presets 
                SET name = {placeholder}, description = {placeholder}, buy_settings_json = {placeholder}, sell_settings_json = {placeholder},
                    use_segmented_tp = {placeholder}, preferred_tp_strategy = {placeholder}, updated_at = CURRENT_TIMESTAMP
                WHERE id = {placeholder} AND user_id = {placeholder}
            ''', (
                name,
                description,
                json.dumps(buy_settings),
                json.dumps(sell_settings),
                use_segmented_tp,
                preferred_tp_strategy,
                preset_id,
                user_id
            ))
        else:
            # Backward compatibility - no ownership check
            cursor.execute(f'''
                UPDATE dbot_presets 
                SET name = {placeholder}, description = {placeholder}, buy_settings_json = {placeholder}, sell_settings_json = {placeholder},
                    use_segmented_tp = {placeholder}, preferred_tp_strategy = {placeholder}, updated_at = CURRENT_TIMESTAMP
                WHERE id = {placeholder}
            ''', (
                name,
                description,
                json.dumps(buy_settings),
                json.dumps(sell_settings),
                use_segmented_tp,
                preferred_tp_strategy,
                preset_id
            ))
        
        conn.commit()
        success = cursor.rowcount > 0
        
        if success:
            log_info(f"Successfully updated preset {preset_id}")
        else:
            log_warn(f"No rows updated for preset {preset_id} - either doesn't exist or not owned by user")
            
        return success
        
    except Exception as e:
        log_error(f"Error updating preset {preset_id}: {e}")
        import traceback
        log_error(traceback.format_exc())
        return False
    finally:
        if conn:
            conn.close()


def build_segmented_tp_config(tp_recommendations: Dict, strategy_type: str) -> List[Dict]:
    """
    Convert WHAD's 6 segmented TPs to DBot's stopEarnGroup format
    
    WHAD Format:
    tp_recommendations = {
        "dynamic": {
            "formatted_tps": ["+120% → 20%", "+240% → 15%", ...],
            "sell_percentages": [20, 15, 18, 12, 10, 8],
            "moonbag_percent": 17.0
        }
    }
    
    DBot Format:
    stopEarnGroup = [
        {"pricePercent": 1.2, "amountPercent": 0.2},  # TP1: +120%, sell 20%
        {"pricePercent": 2.4, "amountPercent": 0.15}, # TP2: +240%, sell 15%
        ...
    ]
    """
    try:
        if not tp_recommendations or strategy_type not in tp_recommendations:
            log_warn(f"No TP recommendations found for strategy: {strategy_type}")
            return []
            
        strategy_data = tp_recommendations[strategy_type]
        formatted_tps = strategy_data.get('formatted_tps', [])
        sell_percentages = strategy_data.get('sell_percentages', [])
        
        stop_earn_group = []
        
        for i, (tp_str, sell_pct) in enumerate(zip(formatted_tps, sell_percentages)):
            try:
                # Extract percentage from "+120% → 20%" format
                if '→' in tp_str:
                    profit_part = tp_str.split('→')[0].strip()
                    profit_percent = float(profit_part.replace('+', '').replace('%', ''))
                    
                    # Convert to DBot format
                    # DBot pricePercent is the multiplier (e.g., 120% = 1.2)
                    price_percent = profit_percent / 100.0
                    amount_percent = sell_pct / 100.0
                    
                    stop_earn_group.append({
                        "pricePercent": price_percent,
                        "amountPercent": amount_percent
                    })
                    
                    # DBot API supports max 6 levels
                    if len(stop_earn_group) >= 6:
                        break
                        
            except (ValueError, IndexError) as e:
                log_warn(f"Error parsing TP level {i+1}: {tp_str} - {e}")
                continue
        
        log_info(f"Built {len(stop_earn_group)} segmented TP levels for {strategy_type} strategy")
        return stop_earn_group
        
    except Exception as e:
        log_error(f"Error building segmented TP config: {e}")
        return []


def build_segmented_sl_config(base_sl_percent: float, levels: int = 3) -> List[Dict]:
    """
    Build progressive stop loss levels
    
    Example:
    stopLossGroup = [
        {"pricePercent": 0.2, "amountPercent": 0.5},  # -20%, sell 50%
        {"pricePercent": 0.35, "amountPercent": 0.3}, # -35%, sell 30%
        {"pricePercent": 0.5, "amountPercent": 0.2}   # -50%, sell 20%
    ]
    """
    try:
        stop_loss_group = []
        
        # Progressive SL levels with increasing severity
        sl_multipliers = [0.6, 1.0, 1.4]  # 60%, 100%, 140% of base SL
        sell_percentages = [0.5, 0.3, 0.2]  # Sell 50%, 30%, 20% at each level
        
        for i in range(min(levels, len(sl_multipliers))):
            sl_percent = base_sl_percent * sl_multipliers[i]
            sell_percent = sell_percentages[i]
            
            stop_loss_group.append({
                "pricePercent": sl_percent,
                "amountPercent": sell_percent
            })
        
        log_info(f"Built {len(stop_loss_group)} segmented SL levels with base {base_sl_percent*100}%")
        return stop_loss_group
        
    except Exception as e:
        log_error(f"Error building segmented SL config: {e}")
        return []


def save_enhanced_preset(
    name: str, 
    description: str, 
    buy_settings: Dict, 
    sell_settings: Dict,
    use_segmented_tp: bool = False,
    preferred_tp_strategy: str = 'conservative',
    base_sl_percent: float = 0.3,
    segmented_tp_config: Dict = None,
    segmented_sl_config: Dict = None,
    user_id: int = None
) -> Optional[int]:
    """Save enhanced preset with segmented TP/SL support"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if user_id column exists and detect database type
        placeholder = get_db_param_placeholder(conn)
        columns = get_table_columns(conn, 'dbot_presets')
        is_postgresql = hasattr(conn, 'server_version')
        
        # Convert settings to JSON
        buy_json = json.dumps(buy_settings)
        sell_json = json.dumps(sell_settings)
        segmented_tp_json = json.dumps(segmented_tp_config) if segmented_tp_config else None
        segmented_sl_json = json.dumps(segmented_sl_config) if segmented_sl_config else None
        
        preset_id = None
        
        if 'user_id' in columns and user_id:
            if is_postgresql:
                # PostgreSQL - use RETURNING clause
                cursor.execute(f'''
                    INSERT INTO dbot_presets 
                    (user_id, name, description, buy_settings_json, sell_settings_json, 
                     use_segmented_tp, preferred_tp_strategy, base_sl_percent,
                     segmented_tp_json, segmented_sl_json)
                    VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
                    RETURNING id
                ''', (user_id, name, description, buy_json, sell_json, 
                      use_segmented_tp, preferred_tp_strategy, base_sl_percent,
                      segmented_tp_json, segmented_sl_json))
                preset_id = cursor.fetchone()[0]
            else:
                # SQLite - use lastrowid
                cursor.execute(f'''
                    INSERT INTO dbot_presets 
                    (user_id, name, description, buy_settings_json, sell_settings_json, 
                     use_segmented_tp, preferred_tp_strategy, base_sl_percent,
                     segmented_tp_json, segmented_sl_json)
                    VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
                ''', (user_id, name, description, buy_json, sell_json, 
                      use_segmented_tp, preferred_tp_strategy, base_sl_percent,
                      segmented_tp_json, segmented_sl_json))
                preset_id = cursor.lastrowid
        else:
            if is_postgresql:
                # PostgreSQL - use RETURNING clause
                cursor.execute(f'''
                    INSERT INTO dbot_presets 
                    (name, description, buy_settings_json, sell_settings_json, 
                     use_segmented_tp, preferred_tp_strategy, base_sl_percent,
                     segmented_tp_json, segmented_sl_json)
                    VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
                    RETURNING id
                ''', (name, description, buy_json, sell_json, 
                      use_segmented_tp, preferred_tp_strategy, base_sl_percent,
                      segmented_tp_json, segmented_sl_json))
                preset_id = cursor.fetchone()[0]
            else:
                # SQLite - use lastrowid
                cursor.execute(f'''
                    INSERT INTO dbot_presets 
                    (name, description, buy_settings_json, sell_settings_json, 
                     use_segmented_tp, preferred_tp_strategy, base_sl_percent,
                     segmented_tp_json, segmented_sl_json)
                    VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
                ''', (name, description, buy_json, sell_json, 
                      use_segmented_tp, preferred_tp_strategy, base_sl_percent,
                      segmented_tp_json, segmented_sl_json))
                preset_id = cursor.lastrowid
        
        conn.commit()
        conn.close()
        
        log_info(f"Enhanced preset saved: {name} (ID: {preset_id}, Segmented TP: {use_segmented_tp})")
        return preset_id
        
    except Exception as e:
        log_error(f"Error saving enhanced preset: {e}")
        import traceback
        log_error(traceback.format_exc())
        return None


def validate_preset_settings(buy_settings: Dict, sell_settings: Dict) -> Tuple[bool, List[str]]:
    """Comprehensive validation for preset settings
    
    Returns:
        Tuple of (is_valid, error_messages)
    """
    errors = []
    
    # Validate buy settings
    if not isinstance(buy_settings, dict):
        errors.append("Buy settings must be a dictionary")
        return False, errors
    
    # Required buy fields for DBot API
    buy_required = [
        'enabled', 'buyAmountType', 'maxBuyAmountUI', 'maxSlippage',
        'retries', 'concurrentNodes', 'jitoTip', 'priorityFee',
        'customFeeAndTip', 'skipFreezableToken', 'skipMintableToken'
    ]
    for field in buy_required:
        if field not in buy_settings:
            errors.append(f"Buy settings missing required field: {field}")
    
    # Validate buy amount type
    valid_buy_types = ['fixed_amount', 'follow_amount', 'follow_ratio']
    if buy_settings.get('buyAmountType') not in valid_buy_types:
        errors.append(f"Invalid buyAmountType. Must be one of: {valid_buy_types}")
    
    # Validate numeric values
    try:
        max_buy = float(buy_settings.get('maxBuyAmountUI', 0) or 0)
        if max_buy <= 0:
            errors.append("maxBuyAmountUI must be greater than 0")
        elif max_buy > 100:
            errors.append("maxBuyAmountUI seems too high (>100 SOL)")
    except (ValueError, TypeError):
        errors.append("maxBuyAmountUI must be a valid number")
    
    # Validate slippage
    slippage = buy_settings.get('maxSlippage', 0) or 0
    if not (0 < slippage <= 1):
        errors.append("maxSlippage must be between 0 and 1 (0-100%)")
    
    # Validate market cap filters
    min_mc = buy_settings.get('minTokenMCUSD', 0) or 0
    max_mc = buy_settings.get('maxTokenMCUSD', 0) or 0
    if max_mc > 0 and min_mc > max_mc:
        errors.append("minTokenMCUSD cannot be greater than maxTokenMCUSD")
    
    # Validate sell settings
    if not isinstance(sell_settings, dict):
        errors.append("Sell settings must be a dictionary")
        return False, errors
    
    # Required sell fields for DBot API
    sell_required = [
        'enabled', 'mode', 'sellAmountType', 'sellSpeedType', 'maxSlippage',
        'retries', 'concurrentNodes', 'jitoTip', 'priorityFee',
        'customFeeAndTip', 'pnlOrderUseMidPrice'
    ]
    for field in sell_required:
        if field not in sell_settings:
            errors.append(f"Sell settings missing required field: {field}")
    
    # Validate sell mode
    valid_modes = ['only_copy', 'only_pnl', 'mixed']
    if sell_settings.get('mode') not in valid_modes:
        errors.append(f"Invalid sell mode. Must be one of: {valid_modes}")
    
    # Validate sell amount type
    valid_sell_types = ['all', 'percent', 'follow_ratio']
    if sell_settings.get('sellAmountType') not in valid_sell_types:
        errors.append(f"Invalid sellAmountType. Must be one of: {valid_sell_types}")
    
    # Validate sell speed type
    valid_speed_types = ['fast', 'accurate', 'slow']
    if sell_settings.get('sellSpeedType') not in valid_speed_types:
        errors.append(f"Invalid sellSpeedType. Must be one of: {valid_speed_types}")
    
    # Validate segmented TP/SL if present
    if 'stopEarnGroup' in sell_settings:
        stop_earn_group = sell_settings['stopEarnGroup']
        if not isinstance(stop_earn_group, list):
            errors.append("stopEarnGroup must be a list")
        elif len(stop_earn_group) > 6:
            errors.append("stopEarnGroup cannot have more than 6 levels")
        else:
            for i, tp in enumerate(stop_earn_group):
                if not isinstance(tp, dict):
                    errors.append(f"TP level {i+1} must be a dictionary")
                elif 'pricePercent' not in tp or 'amountPercent' not in tp:
                    errors.append(f"TP level {i+1} missing pricePercent or amountPercent")
                else:
                    if tp['pricePercent'] <= 0:
                        errors.append(f"TP level {i+1} pricePercent must be positive")
                    if not 0 < tp['amountPercent'] <= 1:
                        errors.append(f"TP level {i+1} amountPercent must be between 0 and 1")
    
    # Validate single TP/SL if no segmented
    if 'stopEarnGroup' not in sell_settings and sell_settings.get('mode') == 'mixed':
        if 'stopEarnPercent' not in sell_settings:
            errors.append("stopEarnPercent required when mode is 'mixed' without segmented TP")
        if 'stopLossPercent' not in sell_settings:
            errors.append("stopLossPercent required when mode is 'mixed' without segmented TP")
    
    return len(errors) == 0, errors


def validate_dbot_task_config(config: Dict) -> Tuple[bool, List[str]]:
    """Validate complete DBot task configuration before API call
    
    Returns:
        Tuple of (is_valid, error_messages)
    """
    errors = []
    
    # Required top-level fields
    required_fields = ['enabled', 'name', 'chain', 'targetIds', 'buySettings', 'sellSettings']
    for field in required_fields:
        if field not in config:
            errors.append(f"Missing required field: {field}")
    
    # Optional fields that should not be empty strings if present
    optional_fields = ['walletId', 'groupId']
    for field in optional_fields:
        if field in config and config[field] == "":
            # Remove empty string fields as they may cause API errors
            config.pop(field)
    
    # Validate chain
    valid_chains = ['solana', 'ethereum', 'base', 'bsc', 'tron']
    if config.get('chain') not in valid_chains:
        errors.append(f"Invalid chain. Must be one of: {valid_chains}")
    
    # Validate targetIds
    target_ids = config.get('targetIds', [])
    if not isinstance(target_ids, list) or len(target_ids) == 0:
        errors.append("targetIds must be a non-empty list")
    elif len(target_ids) > 10:
        errors.append("targetIds cannot have more than 10 addresses")
    
    # Validate buy/sell settings
    if 'buySettings' in config and 'sellSettings' in config:
        settings_valid, settings_errors = validate_preset_settings(
            config['buySettings'], 
            config['sellSettings']
        )
        if not settings_valid:
            errors.extend(settings_errors)
    
    return len(errors) == 0, errors


def validate_preset_name(name: str) -> Tuple[bool, str]:
    """Validate preset name
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not name:
        return False, "Preset name cannot be empty"
    
    if len(name) > 50:
        return False, "Preset name cannot exceed 50 characters"
    
    # Check for invalid characters
    import re
    if not re.match(r'^[a-zA-Z0-9\s\-_]+$', name):
        return False, "Preset name can only contain letters, numbers, spaces, hyphens, and underscores"
    
    # Check if name already exists
    existing = get_preset_by_name(name)
    if existing:
        return False, f"Preset with name '{name}' already exists"
    
    return True, "" 