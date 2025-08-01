"""
DBot API Routes
Admin configuration and copy trading task management
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
import json
import time
from functools import wraps
from collections import OrderedDict

from services.dbot_service import DBotService, get_dbot_service
from core.dbot_helpers import (
    get_dbot_config, save_dbot_config, initialize_dbot_groups,
    get_all_presets, save_preset, get_preset_by_name, validate_preset_settings,
    build_dbot_task_config, save_copy_task, get_user_copy_tasks,
    init_dbot_tables, save_enhanced_preset,
    build_segmented_tp_config, build_segmented_sl_config,
    validate_preset_name, validate_dbot_task_config, get_user_dbot_config
)
from core.logging_config import log_info, log_error, log_warn


def dbot_access_required(f):
    """Decorator to require DBot access (user permission or admin)"""
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({'error': 'Authentication required'}), 401
        
        # Check if user has DBot access or is admin
        if not (hasattr(current_user, 'has_dbot_access') and current_user.has_dbot_access) and not current_user.is_administrator():
            return jsonify({'error': 'DBot access required. Please contact admin for access.'}), 403
        
        return f(*args, **kwargs)
    return decorated_function

# Create the blueprint
dbot_api = Blueprint('dbot', __name__)

def create_dbot_routes(db):
    """Create DBot management routes blueprint"""
    
    # Use the global blueprint
    global dbot_api
    dbot_bp = dbot_api
    
    # Store db reference for use in routes
    _db = db
    
    @dbot_bp.route('/init', methods=['POST'])
    @dbot_access_required
    def init_dbot():
        """Initialize DBot system (tables and default presets)"""
        
        try:
            # Initialize database tables
            if not init_dbot_tables():
                return jsonify({'error': 'Failed to initialize database tables'}), 500
            
            # No longer create default presets - users will create their own
            log_info("DBot tables initialized - users can now create custom presets")
            
            return jsonify({'message': 'DBot system initialized successfully'})
            
        except Exception as e:
            log_error(f"Error initializing DBot system: {e}")
            return jsonify({'error': 'Failed to initialize DBot system'}), 500
    
    @dbot_bp.route('/validate_config', methods=['GET'])
    @dbot_access_required
    def validate_config():
        """Validate user's DBot configuration is complete"""
        try:
            # Get user's configuration
            config = get_user_dbot_config(current_user)
            
            # Check API key
            api_key = config.get('api_key', '')
            has_api_key = bool(api_key)
            
            # Check wallet ID
            wallet_id = config.get('wallet_id', '')
            has_wallet_id = bool(wallet_id)
            
            # Test service creation
            service_available = False
            if has_api_key:
                service = get_dbot_service(current_user)
                service_available = service is not None
            
            # Build validation result
            validation = {
                'is_complete': has_api_key and has_wallet_id and service_available,
                'has_api_key': has_api_key,
                'has_wallet_id': has_wallet_id,
                'service_available': service_available,
                'wallet_id': wallet_id if has_wallet_id else None,
                'api_key_masked': f"{api_key[:4]}...{api_key[-4:]}" if has_api_key and len(api_key) > 8 else None
            }
            
            # Add helpful messages
            if not has_api_key:
                validation['message'] = 'DBot API key not configured. Please go to DBot Settings and add your API key.'
            elif not has_wallet_id:
                validation['message'] = 'DBot Wallet ID not configured. Please go to DBot Settings and add your Wallet ID.'
            elif not service_available:
                validation['message'] = 'DBot service initialization failed. Please check your API key is valid.'
            else:
                validation['message'] = 'DBot configuration is complete and valid.'
            
            return jsonify(validation)
            
        except Exception as e:
            log_error(f"Error validating DBot config: {e}")
            return jsonify({
                'error': 'Failed to validate configuration',
                'details': str(e)
            }), 500
    
    @dbot_bp.route('/test_auth', methods=['GET'])
    @login_required
    def test_auth():
        """Test different authentication methods to find the working one"""
        if not current_user.is_administrator():
            return jsonify({'error': 'Admin access required'}), 403
            
        try:
            service = get_dbot_service(current_user)
            if not service:
                return jsonify({'error': 'DBot service not configured for your account. Please configure your API key in DBot Settings.'}), 400
                
            # Test different auth methods
            results = service.test_auth_methods()
            
            # Find working method
            working_method = None
            for method, result in results.items():
                if isinstance(result, dict) and result.get('success'):
                    working_method = method
                    break
            
            return jsonify({
                'success': True,
                'working_method': working_method,
                'test_results': results
            })
            
        except Exception as e:
            log_error(f"Error testing DBot auth: {e}")
            return jsonify({'error': str(e)}), 500
    
    @dbot_bp.route('/config', methods=['GET', 'POST'])
    @dbot_access_required
    def dbot_config():
        """Get or update DBot configuration"""
            
        if request.method == 'GET':
            try:
                # Explicitly refresh user data to ensure we have latest wallet ID
                _db.session.refresh(current_user)
                
                # Get user's personal DBot configuration
                api_key = current_user.get_dbot_api_key()
                wallet_id = current_user.get_dbot_wallet_id()
                
                log_info(f"Loading DBot config for user {current_user.username}: wallet_id='{wallet_id}', api_key_set={bool(api_key)}")
                
                return jsonify({
                    'api_key': api_key,
                    'api_key_set': bool(api_key),
                    'api_base_url': 'https://api-bot-v1.dbotx.com',
                    'groups_initialized': len(get_all_presets(user_id=current_user.id)) > 0,
                    'wallet_id': wallet_id
                })
            except Exception as e:
                log_error(f"Error getting DBot config: {e}")
                return jsonify({'error': 'Failed to get configuration'}), 500
        
        elif request.method == 'POST':
            try:
                data = request.get_json()
                api_key = data.get('api_key')
                wallet_id = data.get('wallet_id', '')
                
                if not api_key:
                    return jsonify({'error': 'API key is required'}), 400
                
                # Test API key
                dbot_service = DBotService(api_key)
                if not dbot_service.test_connection():
                    return jsonify({'error': 'Invalid API key or DBot service unavailable'}), 400
                
                # Save user's personal API key and wallet ID
                try:
                    # Save API key to user profile
                    current_user.set_dbot_api_key(api_key)
                    if api_key:
                        log_info(f"Updated DBot API key for user {current_user.username}")
                    
                    # Save wallet ID to user profile (even if empty to allow clearing)
                    log_info(f"Attempting to save wallet ID '{wallet_id}' for user {current_user.username}")
                    current_user.set_dbot_wallet_id(wallet_id)
                    
                    # Force another commit to be absolutely sure
                    _db.session.commit()
                    
                    # Force refresh from database to ensure we have latest data
                    _db.session.refresh(current_user)
                    
                    # Verify it was saved by querying database directly
                    saved_id = current_user.get_dbot_wallet_id()
                    log_info(f"Verification after save - Expected: '{wallet_id}', Got: '{saved_id}'")
                    
                    if wallet_id and saved_id != wallet_id:
                        log_error(f"Wallet ID mismatch after save! Expected: '{wallet_id}', Got: '{saved_id}'")
                        # Try one more time with explicit commit
                        current_user.dbot_wallet_id = wallet_id
                        _db.session.commit()
                        _db.session.refresh(current_user)
                        saved_id = current_user.get_dbot_wallet_id()
                        log_info(f"Second attempt - Got: '{saved_id}'")
                        
                    if wallet_id:
                        log_info(f"Successfully updated DBot wallet ID for user {current_user.username}: {wallet_id}")
                    else:
                        log_info(f"Cleared DBot wallet ID for user {current_user.username}")
                except Exception as e:
                    log_error(f"Error saving user DBot configuration: {e}")
                    return jsonify({'error': 'Failed to save configuration'}), 500
                
                # Initialize groups if they don't exist
                if not initialize_dbot_groups(dbot_service):
                    log_warn("Failed to initialize some DBot groups")
                
                log_info("DBot configuration saved and groups initialized")
                return jsonify({'message': 'DBot configuration saved successfully'})
                
            except Exception as e:
                log_error(f"Error saving DBot config: {e}")
                return jsonify({'error': 'Failed to save configuration'}), 500
    
    @dbot_bp.route('/groups', methods=['GET'])
    @dbot_access_required
    def get_dbot_groups():
        """Get all user's groups from DBot API"""
        try:
            # Get DBot service with user's API key
            dbot_service = get_dbot_service(current_user)
            if not dbot_service:
                return jsonify({
                    'error': 'DBot API key not configured. Please go to DBot Settings and add your API key first.'
                }), 400
            
            # Fetch groups from DBot API
            groups = dbot_service.get_groups()
            if groups is None:
                return jsonify({'error': 'Failed to fetch groups from DBot API'}), 500
            
            # Format groups for frontend
            formatted_groups = []
            for group in groups:
                formatted_groups.append({
                    'id': group.get('id', ''),
                    'name': group.get('name', 'Unnamed Group'),
                    'type': group.get('type', 'follow_order')
                })
            
            log_info(f"Retrieved {len(formatted_groups)} groups for user {current_user.username}")
            return jsonify({
                'success': True,
                'groups': formatted_groups
            })
            
        except Exception as e:
            log_error(f"Error fetching DBot groups: {e}")
            return jsonify({'error': 'Failed to fetch groups'}), 500
    
    @dbot_bp.route('/presets', methods=['GET', 'POST'])
    @dbot_access_required
    def dbot_presets():
        """Get all presets or create new preset"""
        # Now accessible to users with DBot access
            
        if request.method == 'GET':
            try:
                # Get only presets for the current user
                presets = get_all_presets(user_id=current_user.id)
                
                # Ensure all presets have required fields for UI
                for preset in presets:
                    # Add dex_filter if missing
                    if 'dex_filter' not in preset:
                        preset['dex_filter'] = ['raydium_amm', 'pump']
                    
                    # Ensure buy/sell settings are properly formatted
                    if isinstance(preset.get('buy_settings'), str):
                        preset['buy_settings'] = json.loads(preset['buy_settings'])
                    if isinstance(preset.get('sell_settings'), str):
                        preset['sell_settings'] = json.loads(preset['sell_settings'])
                
                return jsonify({'presets': presets})
            except Exception as e:
                log_error(f"Error getting presets: {e}")
                return jsonify({'error': 'Failed to get presets'}), 500
        
        elif request.method == 'POST':
            try:
                data = request.get_json()
                
                # Use DBotPreset for validation and creation
                from core.dbot_preset import DBotPreset
                
                # Create preset instance
                preset = DBotPreset()
                
                # Update with provided data
                preset.set_basic_info(
                    name=data.get('name', ''),
                    enabled=data.get('enabled', True)
                )
                
                # Set buy/sell settings
                if 'buy_settings' in data:
                    preset.data['buySettings'] = data['buy_settings']
                if 'sell_settings' in data:
                    preset.data['sellSettings'] = data['sell_settings']
                
                # Set DEX filter if provided
                if 'dex_filter' in data:
                    preset.set_dex_filter(data['dex_filter'])
                
                # Validate preset
                is_valid, errors = preset.validate()
                if not is_valid:
                    return jsonify({
                        'success': False,
                        'message': 'Invalid preset configuration',
                        'errors': errors
                    }), 400
                
                # Get storage format
                storage_data = preset.to_storage_format()
                
                # Save preset with current user's ID
                preset_id = save_enhanced_preset(
                    name=data['name'],
                    description=data.get('description', ''),
                    buy_settings=storage_data['buy_settings'],
                    sell_settings=storage_data['sell_settings'],
                    use_segmented_tp=data.get('use_segmented_tp', False),
                    preferred_tp_strategy=data.get('preferred_tp_strategy', 'conservative'),
                    base_sl_percent=0.3,
                    user_id=current_user.id
                )
                
                if preset_id:
                    log_info(f"Created preset: {data['name']}")
                    return jsonify({'success': True, 'message': 'Preset created successfully', 'preset_id': preset_id})
                else:
                    return jsonify({'success': False, 'message': 'Failed to create preset'}), 500
                    
            except Exception as e:
                log_error(f"Error creating preset: {e}")
                return jsonify({'success': False, 'message': str(e)}), 500
    
    @dbot_bp.route('/presets/<preset_name>', methods=['GET', 'PUT', 'DELETE'])
    @dbot_access_required
    def dbot_preset_detail(preset_name):
        """Get, update or delete specific preset"""
        # Now accessible to users with DBot access
            
        if request.method == 'GET':
            try:
                preset = get_preset_by_name(preset_name, user_id=current_user.id)
                if preset:
                    return jsonify({'preset': preset})
                else:
                    return jsonify({'error': 'Preset not found'}), 404
            except Exception as e:
                log_error(f"Error getting preset {preset_name}: {e}")
                return jsonify({'error': 'Failed to get preset'}), 500
        
        elif request.method == 'PUT':
            try:
                data = request.get_json()
                preset = get_preset_by_name(preset_name, user_id=current_user.id)
                if not preset:
                    return jsonify({'error': 'Preset not found'}), 404
                
                # Use DBotPreset for validation
                from core.dbot_preset import DBotPreset
                
                # Create preset instance from existing data
                preset_obj = DBotPreset.from_storage_format(preset['name'], preset)
                
                # Update with new data
                if 'name' in data:
                    preset_obj.set_basic_info(data['name'], data.get('enabled', True))
                if 'buy_settings' in data:
                    preset_obj.data['buySettings'] = data['buy_settings']
                if 'sell_settings' in data:
                    preset_obj.data['sellSettings'] = data['sell_settings']
                if 'dex_filter' in data:
                    preset_obj.set_dex_filter(data['dex_filter'])
                
                # Validate
                is_valid, errors = preset_obj.validate()
                if not is_valid:
                    return jsonify({
                        'error': 'Invalid preset configuration',
                        'errors': errors
                    }), 400
                
                # Get storage format
                storage_data = preset_obj.to_storage_format()
                
                # Update preset with ownership validation
                from core.dbot_helpers import update_preset
                success = update_preset(
                    preset['id'],
                    name=data.get('name', preset['name']),
                    description=data.get('description', preset['description']),
                    buy_settings=storage_data['buy_settings'],
                    sell_settings=storage_data['sell_settings'],
                    use_segmented_tp=data.get('use_segmented_tp', preset.get('use_segmented_tp', False)),
                    preferred_tp_strategy=data.get('preferred_tp_strategy', preset.get('preferred_tp_strategy', 'conservative')),
                    user_id=current_user.id
                )
                
                if success:
                    log_info(f"Updated preset: {preset_name}")
                    return jsonify({'message': 'Preset updated successfully'})
                else:
                    return jsonify({'error': 'Failed to update preset'}), 500
                    
            except Exception as e:
                log_error(f"Error updating preset {preset_name}: {e}")
                return jsonify({'error': str(e)}), 500
        
        elif request.method == 'DELETE':
            try:
                preset = get_preset_by_name(preset_name, user_id=current_user.id)
                if not preset:
                    return jsonify({'success': False, 'message': 'Preset not found'}), 404
                
                # Delete preset from database with ownership validation
                from core.dbot_helpers import delete_preset
                success = delete_preset(preset['id'], user_id=current_user.id)
                
                if success:
                    log_info(f"Deleted preset: {preset_name}")
                    return jsonify({'success': True, 'message': 'Preset deleted successfully'})
                else:
                    return jsonify({'success': False, 'message': 'Failed to delete preset'}), 500
                
            except Exception as e:
                log_error(f"Error deleting preset {preset_name}: {e}")
                return jsonify({'success': False, 'message': str(e)}), 500
    
    @dbot_bp.route('/create_task', methods=['POST'])
    @dbot_access_required
    def create_copy_task():
        """Create a copy trading task directly from JSON configuration"""
        try:
            data = request.get_json()
            
            # Check if this is a direct task creation (full config) or preset-based
            if 'enabled' in data and 'name' in data and 'buySettings' in data and 'sellSettings' in data:
                # Direct task creation with full configuration
                task_config = data
                
                # Auto-generate task name if it's generic or missing
                if not task_config.get('name') or task_config['name'] in ['task', 'New Task', 'new task', '', 'WILL_BE_AUTO_GENERATED']:
                    # Try to get wallet analysis for the target
                    target_wallets = task_config.get('targetIds', [])
                    if target_wallets:
                        try:
                            from services.wallet_analyzer import analyze_wallet_with_cache
                            wallet_analysis = analyze_wallet_with_cache(target_wallets[0], '7D')
                            if wallet_analysis and not wallet_analysis.get('error'):
                                winrate = int(wallet_analysis.get('win_rate', 0))
                                roi = int(wallet_analysis.get('overall_roi', 0))
                                median_roi = int(wallet_analysis.get('median_roi', 0))
                                score = int(wallet_analysis.get('copy_score', 0))
                                task_config['name'] = f"{winrate}-{roi}-{median_roi}-{score}"
                            else:
                                import time
                                task_config['name'] = f"task-{int(time.time() % 10000)}"
                        except:
                            import time
                            task_config['name'] = f"task-{int(time.time() % 10000)}"
                    else:
                        import time
                        task_config['name'] = f"task-{int(time.time() % 10000)}"
                
                # Auto-fill walletId if not provided or if placeholder
                log_info(f"Task config walletId before processing: '{task_config.get('walletId', 'NOT_PROVIDED')}'")
                
                # Check for various placeholder values and empty strings
                wallet_id_value = task_config.get('walletId', '')
                log_info(f"Wallet ID value from task config: '{wallet_id_value}' (type: {type(wallet_id_value).__name__}, bool: {bool(wallet_id_value)})")
                if not wallet_id_value or wallet_id_value in ['WILL_BE_AUTO_GENERATED', 'WILL_BE_AUTO_FILLED', '', ' ']:
                    # Refresh user data to get latest wallet ID
                    _db.session.refresh(current_user)
                    user_wallet_id = current_user.get_dbot_wallet_id()
                    log_info(f"Retrieved wallet ID for user {current_user.username}: '{user_wallet_id}'")
                    log_info(f"User object state - ID: {current_user.id}, has_dbot_access: {current_user.has_dbot_access}, dbot_wallet_id field: {getattr(current_user, 'dbot_wallet_id', 'FIELD_NOT_FOUND')}")
                    
                    # Also try getting from user config
                    user_config = get_user_dbot_config(current_user)
                    config_wallet_id = user_config.get('wallet_id', '')
                    log_info(f"Wallet ID from user config: '{config_wallet_id}'")
                    
                    # Use whichever is available
                    final_wallet_id = user_wallet_id or config_wallet_id
                    
                    if final_wallet_id:
                        task_config['walletId'] = final_wallet_id
                        log_info(f"Set walletId in task config to: '{final_wallet_id}'")
                    else:
                        log_error(f"No wallet ID found for user {current_user.username} in either user object or config")
                        return jsonify({
                            'error': 'DBot Wallet ID not configured. Please go to DBot Settings and add your Wallet ID first.'
                        }), 400
                else:
                    log_info(f"Using provided walletId: '{task_config['walletId']}' (not a placeholder)")
                
                # Validate required fields
                required_fields = ['enabled', 'name', 'chain', 'walletId', 'targetIds']
                missing_fields = [field for field in required_fields if field not in task_config]
                if missing_fields:
                    return jsonify({'error': f'Missing required fields: {missing_fields}'}), 400
                
                # Get DBot service
                dbot_service = get_dbot_service(current_user)
                if not dbot_service:
                    return jsonify({
                        'error': 'DBot API key not configured. Please go to DBot Settings and add your API key first.'
                    }), 400
                
                # Log task config for debugging
                log_info(f"Final task config walletId: '{task_config.get('walletId', 'MISSING')}'")
                log_info(f"Sending direct task config to DBot: {json.dumps(task_config, indent=2)}")
                
                # Double-check walletId is present and valid
                if 'walletId' not in task_config:
                    log_error("CRITICAL: walletId missing from task_config!")
                    return jsonify({'error': 'Internal error: walletId not set in task configuration'}), 500
                
                wallet_id_value = task_config.get('walletId')
                if not wallet_id_value:
                    log_error(f"CRITICAL: walletId is empty! Value: '{wallet_id_value}'")
                    return jsonify({'error': 'Internal error: walletId is empty'}), 500
                
                # Validate wallet ID format (DBot IDs are typically like "lus8auwp003zvg")
                if len(wallet_id_value) < 10 or ' ' in wallet_id_value:
                    log_error(f"CRITICAL: walletId format appears invalid: '{wallet_id_value}'")
                    return jsonify({
                        'error': f'Invalid wallet ID format. Please ensure you have copied the correct wallet ID from DBot dashboard. Got: "{wallet_id_value}"'
                    }), 400
                    
                # Create task via DBot API
                result = dbot_service.create_copy_task(task_config)
                if not result:
                    log_error("DBot API returned None - check server logs for details")
                    return jsonify({'error': 'Failed to create copy task in DBot. Check server logs for details.'}), 500
                
                # Extract task details for database storage
                wallet_address = task_config.get('targetIds', [''])[0]
                task_name = task_config['name']
                
                # Save minimal task info to database
                task_id = save_copy_task(
                    user_id=current_user.id,
                    wallet_address=wallet_address,
                    preset_name='Direct JSON',
                    group_tier='',
                    tp_strategy='custom',
                    dbot_task_id=result['id'],
                    task_name=task_name
                )
                
                if task_id:
                    log_info(f"Direct copy task created successfully: {task_name} for user {current_user.id}")
                    return jsonify({
                        'message': 'Copy task created successfully',
                        'task_id': result['id'],
                        'dbot_task_id': result['id'],
                        'task_name': task_name
                    })
                else:
                    return jsonify({'error': 'Failed to save task to database'}), 500
            
            else:
                # Legacy preset-based creation (backward compatibility)
                # Validate required fields (wallet ID is now optional)
                required_fields = ['wallet_address', 'preset_name', 'tp_strategy']
                missing_fields = [field for field in required_fields if field not in data]
                if missing_fields:
                    return jsonify({'error': f'Missing required fields: {missing_fields}'}), 400
                
                wallet_address = data['wallet_address']
                preset_name = data['preset_name']
                tp_strategy = data['tp_strategy']
                group_id = data.get('group_id', None)
                
                # Get wallet ID from request or use user's stored wallet ID
                user_wallet_id = data.get('user_wallet_id', '')
                if not user_wallet_id:
                    # Refresh user data to get latest wallet ID
                    _db.session.refresh(current_user)
                    user_wallet_id = current_user.get_dbot_wallet_id()
                    log_info(f"Retrieved wallet ID for user {current_user.username}: '{user_wallet_id}' (legacy endpoint)")
                
                # Validate wallet ID is configured
                if not user_wallet_id:
                    log_error(f"No wallet ID found for user {current_user.username} (legacy endpoint)")
                    return jsonify({
                        'error': 'DBot Wallet ID not configured. Please go to DBot Settings and add your Wallet ID first.'
                    }), 400
                
                wallet_analysis = data.get('wallet_analysis', {})
                
                # Group tier is optional now
                group_tier = data.get('group_tier', '')
                
                # Validate preset exists and belongs to current user
                preset = get_preset_by_name(preset_name, user_id=current_user.id)
                if not preset:
                    # List available presets for debugging
                    all_presets = get_all_presets(user_id=current_user.id)
                    preset_names = [p['name'] for p in all_presets] if all_presets else []
                    log_error(f"Preset '{preset_name}' not found for user {current_user.id}. Available presets: {preset_names}")
                    return jsonify({
                        'error': f'Preset "{preset_name}" not found. Available presets: {preset_names}'
                    }), 400
                
                # Get DBot service
                dbot_service = get_dbot_service(current_user)
                if not dbot_service:
                    return jsonify({
                        'error': 'DBot API key not configured. Please go to DBot Settings and add your API key first.'
                    }), 400
                
                # Build task configuration
                task_config = build_dbot_task_config(
                    wallet_address=wallet_address,
                    preset_name=preset_name,
                    group_tier=group_tier,
                    tp_strategy=tp_strategy,
                    user_wallet_id=user_wallet_id,
                    wallet_analysis=wallet_analysis,
                    group_id=group_id
                )
                
                if not task_config:
                    return jsonify({'error': 'Failed to build task configuration'}), 500
                
                # Log task config for debugging
                log_info(f"Sending task config to DBot: {json.dumps(task_config, indent=2)}")
                
                # Create task via DBot API
                result = dbot_service.create_copy_task(task_config)
                if not result:
                    log_error("DBot API returned None - check server logs for details")
                    return jsonify({'error': 'Failed to create copy task in DBot. Check server logs for details.'}), 500
                
                # Save task to database
                task_id = save_copy_task(
                    user_id=current_user.id,
                    wallet_address=wallet_address,
                    preset_name=preset_name,
                    group_tier=group_tier,
                    tp_strategy=tp_strategy,
                    dbot_task_id=result['id'],
                    task_name=task_config['name']
                )
                
                if task_id:
                    log_info(f"Copy task created successfully: {task_config['name']} for user {current_user.id}")
                    return jsonify({
                        'message': 'Copy task created successfully',
                        'task_id': task_id,
                        'dbot_task_id': result['id'],
                        'task_name': task_config['name']
                    })
                else:
                    return jsonify({'error': 'Failed to save task to database'}), 500
                
        except Exception as e:
            log_error(f"Error creating copy task: {e}")
            return jsonify({'error': str(e)}), 500
    
    @dbot_bp.route('/create-from-analysis', methods=['POST'])
    @dbot_access_required
    def create_copy_task_from_analysis():
        """Create a copy trading task directly from wallet analysis results"""
        try:
            data = request.get_json()
            
            # Validate required fields (wallet ID is now optional)
            required_fields = ['wallet_address']
            missing_fields = [field for field in required_fields if field not in data]
            if missing_fields:
                return jsonify({'error': f'Missing required fields: {missing_fields}'}), 400
            
            wallet_address = data['wallet_address']
            
            # Get wallet ID from request or use user's stored wallet ID
            user_wallet_id = data.get('user_wallet_id', '')
            if not user_wallet_id:
                # Refresh user data to get latest wallet ID
                _db.session.refresh(current_user)
                user_wallet_id = current_user.get_dbot_wallet_id()
                log_info(f"Retrieved wallet ID for user {current_user.username}: '{user_wallet_id}' (create-from-analysis)")
            
            # Validate wallet ID is configured
            if not user_wallet_id:
                log_error(f"No wallet ID found for user {current_user.username} (create-from-analysis)")
                return jsonify({
                    'error': 'DBot Wallet ID not configured. Please go to DBot Settings and add your Wallet ID first.'
                }), 400
            
            preset_name = data.get('preset_name', 'Segmented TP Conservative')
            group_tier = data.get('group_tier', 'standard')
            tp_strategy = data.get('tp_strategy', 'conservative')
            
            # Get wallet analysis from request or fetch it
            wallet_analysis = data.get('wallet_analysis')
            if not wallet_analysis:
                # Fetch wallet analysis if not provided
                from services.wallet_analyzer import analyze_wallet_with_cache
                
                time_period = data.get('time_period', '7D')
                analysis_result = analyze_wallet_with_cache(wallet_address, time_period)
                
                if not analysis_result or 'error' in analysis_result:
                    return jsonify({'error': 'Failed to analyze wallet'}), 400
                
                wallet_analysis = analysis_result
            
            # Extract TP recommendations
            tp_recommendations = wallet_analysis.get('tp_recommendations', {})
            if not tp_recommendations:
                return jsonify({'error': 'No TP recommendations found in wallet analysis'}), 400
            
            # Get or create preset based on analysis
            preset = get_preset_by_name(preset_name, user_id=current_user.id)
            if not preset:
                # Create custom preset based on wallet analysis
                preset_name = f"Custom_{wallet_address[:8]}_{int(time.time())}"
                
                # Use conservative base settings
                buy_settings = {
                    "enabled": True,
                    "buyAmountType": "fixed_amount",
                    "maxBuyAmountUI": "0.1",
                    "buyRatio": 0,
                    "maxBalanceUI": "3.0",
                    "reservedAmountUI": "0.2",
                    "targetMinAmountUI": "0.02",
                    "targetMaxAmountUI": "1.0",
                    "minTokenMCUSD": 100000,
                    "maxTokenMCUSD": 10000000,
                    "maxBuyTax": 0.05,
                    "maxSellTax": 0.05,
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
                    "minLpUsd": 15000,
                    "minTokenAgeMs": 300000,
                    "maxTokenAgeMs": 0,
                    "maxTopHoldPercent": 0.15,
                    "maxBuyTimesPerToken": 3,
                    "maxBuyAmountPerToken": "0.3",
                    "buyExist": False,
                    "buyOncePerWallet": True,
                    "concurrentNodes": 2,
                    "retries": 2
                }
                
                sell_settings = {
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
                
                # Create custom preset for current user
                preset_id = save_enhanced_preset(
                    name=preset_name,
                    description=f"Custom preset based on wallet {wallet_address[:8]} analysis",
                    buy_settings=buy_settings,
                    sell_settings=sell_settings,
                    use_segmented_tp=True,
                    preferred_tp_strategy=tp_strategy,
                    base_sl_percent=0.3,
                    user_id=current_user.id
                )
                
                if not preset_id:
                    return jsonify({'error': 'Failed to create custom preset'}), 500
                
                preset = get_preset_by_name(preset_name, user_id=current_user.id)
            
            # Get DBot service
            dbot_service = get_dbot_service(current_user)
            if not dbot_service:
                return jsonify({
                    'error': 'DBot API key not configured. Please go to DBot Settings and add your API key first.'
                }), 400
            
            # Build task configuration with segmented TPs
            task_config = build_dbot_task_config(
                wallet_address=wallet_address,
                preset_name=preset_name,
                group_tier=group_tier,
                tp_strategy=tp_strategy,
                user_wallet_id=user_wallet_id,
                wallet_analysis=wallet_analysis
            )
            
            if not task_config:
                return jsonify({'error': 'Failed to build task configuration'}), 500
            
            # Always apply segmented TPs from wallet analysis
            stop_earn_group = build_segmented_tp_config(tp_recommendations, tp_strategy)
            if stop_earn_group:
                task_config['sellSettings']['stopEarnGroup'] = stop_earn_group
                # Remove single TP/SL to avoid conflicts
                task_config['sellSettings'].pop('stopEarnPercent', None)
                task_config['sellSettings'].pop('stopLossPercent', None)
                task_config['sellSettings'].pop('stopLossGroup', None)
            
            # Log task config for debugging
            log_info(f"Sending task config to DBot: {json.dumps(task_config, indent=2)}")
            
            # Create task via DBot API
            result = dbot_service.create_copy_task(task_config)
            if not result:
                log_error("DBot API returned None - check server logs for details")
                return jsonify({'error': 'Failed to create copy task in DBot. Check server logs for details.'}), 500
            
            # Save task to database
            task_id = save_copy_task(
                user_id=current_user.id,
                wallet_address=wallet_address,
                preset_name=preset_name,
                group_tier=group_tier,
                tp_strategy=tp_strategy,
                dbot_task_id=result['id'],
                task_name=task_config['name']
            )
            
            if task_id:
                log_info(f"Copy task created from analysis: {task_config['name']} for user {current_user.id}")
                
                # Return detailed response
                return jsonify({
                    'success': True,
                    'message': 'Copy task created successfully from wallet analysis',
                    'task_id': task_id,
                    'dbot_task_id': result['id'],
                    'task_name': task_config['name'],
                    'preset_used': preset_name,
                    'tp_strategy': tp_strategy,
                    'tp_levels': len(task_config['sellSettings'].get('stopEarnGroup', [])),
                    'wallet_score': wallet_analysis.get('copy_score', 'N/A'),
                    'wallet_roi': wallet_analysis.get('overall_roi', 'N/A')
                })
            else:
                return jsonify({'error': 'Failed to save task to database'}), 500
                
        except Exception as e:
            log_error(f"Error creating copy task from analysis: {e}")
            return jsonify({'error': 'Failed to create copy task'}), 500
    
    @dbot_bp.route('/tasks', methods=['GET'])
    @dbot_access_required
    def get_copy_tasks():
        """Get user's copy trading tasks"""
        try:
            tasks = get_user_copy_tasks(current_user.id)
            return jsonify({'tasks': tasks})
            
        except Exception as e:
            log_error(f"Error getting copy tasks: {e}")
            return jsonify({'error': 'Failed to get copy tasks'}), 500
    
    @dbot_bp.route('/tasks/<int:task_id>', methods=['DELETE'])
    @dbot_access_required
    def delete_copy_task(task_id):
        """Delete a copy trading task"""
        try:
            # Get task details
            tasks = get_user_copy_tasks(current_user.id)
            task = next((t for t in tasks if t['id'] == task_id), None)
            
            if not task:
                return jsonify({'error': 'Task not found'}), 404
            
            # Get DBot service
            dbot_service = get_dbot_service(current_user)
            if not dbot_service:
                return jsonify({
                    'error': 'DBot API key not configured. Please go to DBot Settings and add your API key first.'
                }), 400
            
            # Delete from DBot
            if dbot_service.delete_task(task['dbot_task_id']):
                # Update status in database
                # For now, we'll just mark as deleted rather than actually deleting
                # This can be implemented later
                log_info(f"Copy task deleted successfully: {task['task_name']}")
                return jsonify({'message': 'Copy task deleted successfully'})
            else:
                return jsonify({'error': 'Failed to delete task from DBot'}), 500
                
        except Exception as e:
            log_error(f"Error deleting copy task: {e}")
            return jsonify({'error': 'Failed to delete copy task'}), 500
    
    @dbot_bp.route('/test', methods=['GET'])
    @login_required
    def test_dbot_connection():
        """Test DBot API connection"""
        if not current_user.is_administrator():
            return jsonify({'error': 'Admin access required'}), 403
        
        try:
            dbot_service = get_dbot_service(current_user)
            if not dbot_service:
                return jsonify({
                    'error': 'DBot API key not configured. Please go to DBot Settings and add your API key first.',
                    'connected': False
                })
            
            connected = dbot_service.test_connection()
            return jsonify({
                'connected': connected,
                'message': 'Connection successful' if connected else 'Connection failed'
            })
            
        except Exception as e:
            log_error(f"Error testing DBot connection: {e}")
            return jsonify({'error': 'Failed to test connection', 'connected': False}), 500
    
    @dbot_bp.route('/test_auth', methods=['GET'])
    @login_required
    def test_auth_methods():
        """Test all authentication methods to find the working one"""
        if not current_user.is_administrator():
            return jsonify({'error': 'Admin access required'}), 403
        
        try:
            dbot_service = get_dbot_service(current_user)
            if not dbot_service:
                return jsonify({
                    'error': 'DBot API key not configured. Please go to DBot Settings and add your API key first.'
                })
            
            results = dbot_service.test_auth_methods()
            
            # Find working method
            working_method = None
            for method, result in results.items():
                if isinstance(result, dict) and result.get('success'):
                    working_method = method
                    break
            
            return jsonify({
                'results': results,
                'working_method': working_method,
                'message': f'Found working authentication method: {working_method}' if working_method else 'No working authentication method found'
            })
            
        except Exception as e:
            log_error(f"Error testing auth methods: {e}")
            return jsonify({'error': 'Failed to test authentication methods'}), 500
    
    @dbot_bp.route('/debug/wallet_id', methods=['GET'])
    @dbot_access_required
    def debug_wallet_id():
        """Debug endpoint to verify wallet ID persistence"""
        try:
            # Force refresh from database
            _db.session.refresh(current_user)
            
            wallet_id = current_user.get_dbot_wallet_id()
            api_key_set = bool(current_user.get_dbot_api_key())
            
            # Also check raw database value
            raw_wallet_id = current_user.dbot_wallet_id
            
            return jsonify({
                'username': current_user.username,
                'wallet_id': wallet_id,
                'raw_wallet_id': raw_wallet_id,
                'api_key_set': api_key_set,
                'has_dbot_access': current_user.has_dbot_access,
                'is_admin': current_user.is_admin,
                'debug_info': {
                    'wallet_id_empty': wallet_id == '',
                    'wallet_id_none': wallet_id is None,
                    'raw_wallet_id_none': raw_wallet_id is None,
                    'wallet_id_length': len(wallet_id) if wallet_id else 0
                }
            })
        except Exception as e:
            log_error(f"Error in debug_wallet_id: {e}")
            return jsonify({'error': str(e)}), 500
    
    @dbot_bp.route('/test_segmented_tp', methods=['POST'])
    @login_required
    def test_segmented_tp():
        """Test and preview segmented TP configuration"""
        if not current_user.is_administrator():
            return jsonify({'error': 'Admin access required'}), 403
        
        try:
            data = request.get_json()
            
            # Validate required fields
            required_fields = ['tp_recommendations', 'strategy_type']
            if not all(field in data for field in required_fields):
                return jsonify({'error': 'Missing required fields: tp_recommendations, strategy_type'}), 400
            
            tp_recommendations = data['tp_recommendations']
            strategy_type = data['strategy_type']
            base_sl_percent = data.get('base_sl_percent', 0.3)
            
            # Build segmented configurations
            stop_earn_group = build_segmented_tp_config(tp_recommendations, strategy_type)
            stop_loss_group = build_segmented_sl_config(base_sl_percent)
            
            if not stop_earn_group:
                return jsonify({'error': 'Failed to build segmented TP configuration'}), 400
            
            # Return preview
            return jsonify({
                'message': 'Segmented TP configuration built successfully',
                'preview': {
                    'strategy_type': strategy_type,
                    'stop_earn_group': stop_earn_group,
                    'stop_loss_group': stop_loss_group,
                    'total_tp_levels': len(stop_earn_group),
                    'total_sl_levels': len(stop_loss_group)
                }
            })
            
        except Exception as e:
            log_error(f"Error testing segmented TP: {e}")
            return jsonify({'error': 'Failed to test segmented TP configuration'}), 500
    
    return dbot_bp 