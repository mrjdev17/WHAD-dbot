"""
Admin Panel Routes
Handles admin functionality, user management, and system monitoring
"""
import os
from functools import wraps
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user

from legacy_whad import log_info, log_error, log_warn


def admin_required(f):
    """Decorator to require admin privileges"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check if admin functionality is disabled
        ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "asdfghjkl")  # Same default as app.py
        if not ADMIN_PASSWORD:
            log_warn(f"Admin API access denied - ADMIN_PASSWORD not set")
            return jsonify({'error': 'Admin functionality is disabled'}), 403
        
        if not current_user.is_authenticated:
            log_warn(f"Admin API access denied - user not authenticated")
            return jsonify({'error': 'Authentication required'}), 401
        
        if not current_user.is_administrator():
            log_warn(f"Admin API access denied - user {current_user.username} is not admin")
            return jsonify({'error': 'Admin privileges required'}), 403
        
        return f(*args, **kwargs)
    return decorated_function


def admin_page_required(f):
    """Decorator to require admin privileges for HTML pages"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from flask import flash, redirect, url_for
        
        # Check if admin functionality is disabled
        ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "asdfghjkl")  # Same default as app.py
        if not ADMIN_PASSWORD:
            log_warn(f"Admin access denied - ADMIN_PASSWORD not set")
            flash('Admin functionality is disabled', 'error')
            return redirect(url_for('index'))
        
        if not current_user.is_authenticated:
            log_warn(f"Admin access denied - user not authenticated")
            flash('Please log in to access this page', 'info')
            return redirect(url_for('auth.login'))
        
        if not current_user.is_administrator():
            log_warn(f"Admin access denied - user {current_user.username} is not admin")
            flash('Admin privileges required', 'error')
            return redirect(url_for('index'))
        
        return f(*args, **kwargs)
    return decorated_function


def create_admin_routes(db):
    """Create admin panel routes blueprint"""
    
    # Import models
    from models.user import init_user_model
    from models.wallet_scan import init_wallet_scan_model
    from models.whad_api_key import init_whad_api_key_model
    from services.api_key_service import ApiKeyService
    
    User = init_user_model(db)
    WalletScanHistory = init_wallet_scan_model(db)
    WHADApiKey = init_whad_api_key_model(db)
    
    admin_bp = Blueprint('admin', __name__, url_prefix='/admin')
    
    @admin_bp.route('/')
    @login_required
    @admin_page_required
    def admin_dashboard():
        """Admin dashboard page"""
        try:
            # Get basic stats
            total_users = User.query.count()
            active_users = User.query.filter_by(is_active=True).count()
            total_scans = WalletScanHistory.query.count()
            successful_scans = WalletScanHistory.query.filter_by(analysis_success=True).count()
            
            stats = {
                'total_users': total_users,
                'active_users': active_users,
                'total_scans': total_scans,
                'successful_scans': successful_scans,
                'success_rate': (successful_scans / total_scans * 100) if total_scans > 0 else 0
            }
            
            log_info(f"Admin {current_user.username} accessed dashboard")
            return render_template('admin/dashboard.html', stats=stats)
            
        except Exception as e:
            log_error(f"Admin dashboard error: {e}")
            return jsonify({'error': 'Failed to load admin dashboard'}), 500
    
    @admin_bp.route('/users')
    @login_required
    @admin_page_required
    def admin_users():
        """Admin users management page"""
        try:
            users = User.query.all()
            users_data = []
            
            for user in users:
                user_stats = user.get_stats()
                users_data.append(user_stats)
            
            log_info(f"Admin {current_user.username} accessed users page")
            return render_template('admin/users.html', users=users_data)
            
        except Exception as e:
            log_error(f"Admin users error: {e}")
            return jsonify({'error': 'Failed to load users'}), 500
    
    @admin_bp.route('/system_stats')
    @login_required
    @admin_required
    def admin_system_stats():
        """Get system statistics"""
        try:
            # Import file manager for file stats
            from services.file_manager import FileManager
            from services.cache_manager import get_cache
            
            file_manager = FileManager()
            cache = get_cache()
            
            file_stats = file_manager.get_file_stats()
            cache_stats = cache.get_stats() if cache else {}
            
            system_stats = {
                'file_stats': file_stats,
                'cache_stats': cache_stats,
                'database_stats': {
                    'total_users': User.query.count(),
                    'total_scans': WalletScanHistory.query.count()
                }
            }
            
            return jsonify(system_stats)
            
        except Exception as e:
            log_error(f"System stats error: {e}")
            return jsonify({'error': 'Failed to get system stats'}), 500
    
    @admin_bp.route('/cleanup_files', methods=['POST'])
    @login_required
    @admin_required
    def admin_cleanup_files():
        """Clean up old files"""
        try:
            from services.file_manager import FileManager
            file_manager = FileManager()
            
            max_age_hours = request.json.get('max_age_hours', 24)
            deleted_count = file_manager.cleanup_old_files(max_age_hours)
            
            log_info(f"Admin {current_user.username} cleaned up {deleted_count} files")
            return jsonify({
                'message': f'Cleaned up {deleted_count} files',
                'deleted_count': deleted_count
            })
            
        except Exception as e:
            log_error(f"File cleanup error: {e}")
            return jsonify({'error': 'Failed to cleanup files'}), 500

    @admin_bp.route('/clear_cache', methods=['POST'])
    @login_required
    @admin_required
    def admin_clear_cache():
        """Clear application cache to save memory and costs"""
        try:
            from services.cache_manager import get_cache
            cache = get_cache()
            
            if cache:
                cache_stats_before = cache.get_stats()
                cleared_count = cache.clear()
                
                log_info(f"Admin {current_user.username} cleared cache - {cleared_count} items removed")
                return jsonify({
                    'success': True,
                    'message': f'Cache cleared successfully! Removed {cleared_count} items',
                    'cleared_count': cleared_count,
                    'stats_before': cache_stats_before
                })
            else:
                return jsonify({
                    'success': False,
                    'message': 'Cache service not available'
                })
                
        except Exception as e:
            log_error(f"Cache clear error: {e}")
            return jsonify({'error': 'Failed to clear cache'}), 500
    
    @admin_bp.route('/users/<int:user_id>/toggle_dbot_access', methods=['POST'])
    @login_required
    @admin_required
    def toggle_dbot_access(user_id):
        """Grant or revoke DBot access for a specific user"""
        try:
            user = User.query.get(user_id)
            if not user:
                return jsonify({'error': 'User not found'}), 404
            
            # Toggle DBot access
            if user.has_dbot_access:
                user.revoke_dbot_access()
                action = "revoked"
            else:
                user.grant_dbot_access()
                action = "granted"
            
            log_info(f"Admin {current_user.username} {action} DBot access for user {user.username}")
            return jsonify({
                'success': True,
                'message': f'DBot access {action} for user {user.username}',
                'has_dbot_access': user.has_dbot_access
            })
            
        except Exception as e:
            log_error(f"Error toggling DBot access: {e}")
            return jsonify({'error': 'Failed to toggle DBot access'}), 500
    
    @admin_bp.route('/dbot/overview', methods=['GET'])
    @login_required
    @admin_required
    def dbot_overview():
        """Get overview of DBot usage and users"""
        try:
            # Get users with DBot access
            dbot_users = User.query.filter_by(has_dbot_access=True).all()
            
            # Get all copy tasks
            from core.dbot_helpers import get_db_connection
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # Get active tasks count
            cursor.execute("""
                SELECT COUNT(*) FROM dbot_copy_tasks 
                WHERE status = 'active'
            """)
            active_tasks = cursor.fetchone()[0]
            
            # Get tasks by user
            cursor.execute("""
                SELECT u.username, COUNT(t.id) as task_count
                FROM dbot_copy_tasks t
                JOIN user u ON t.user_id = u.id
                WHERE t.status = 'active'
                GROUP BY u.id, u.username
            """)
            tasks_by_user = cursor.fetchall()
            
            conn.close()
            
            # Build response
            overview = {
                'total_dbot_users': len(dbot_users),
                'active_tasks': active_tasks,
                'users': [],
                'tasks_by_user': [{'username': row[0], 'task_count': row[1]} for row in tasks_by_user]
            }
            
            # Add user details
            for user in dbot_users:
                user_info = {
                    'id': user.id,
                    'username': user.username,
                    'has_dbot_access': user.has_dbot_access,
                    'is_admin': user.is_admin,
                    'dbot_wallet_id': user.dbot_wallet_id or 'Not set'
                }
                overview['users'].append(user_info)
            
            return jsonify(overview)
            
        except Exception as e:
            log_error(f"Error getting DBot overview: {e}")
            return jsonify({'error': 'Failed to get DBot overview'}), 500

    @admin_bp.route('/memory_cleanup', methods=['POST'])
    @login_required
    @admin_required
    def admin_memory_cleanup():
        """Comprehensive memory and resource cleanup"""
        try:
            import gc
            from services.file_manager import FileManager
            from services.cache_manager import get_cache
            
            cleanup_results = {
                'cache_cleared': 0,
                'files_deleted': 0,
                'memory_freed': 0
            }
            
            # Clear cache
            cache = get_cache()
            if cache:
                cleanup_results['cache_cleared'] = cache.clear()
            
            # Clean up old files
            file_manager = FileManager()
            max_age_hours = request.json.get('max_age_hours', 6)  # More aggressive for memory cleanup
            cleanup_results['files_deleted'] = file_manager.cleanup_old_files(max_age_hours)
            
            # Force garbage collection
            gc.collect()
            cleanup_results['memory_freed'] = 1  # Symbolic, actual measurement is complex
            
            log_info(f"Admin {current_user.username} performed memory cleanup: {cleanup_results}")
            return jsonify({
                'success': True,
                'message': 'Memory cleanup completed successfully!',
                'results': cleanup_results
            })
            
        except Exception as e:
            log_error(f"Memory cleanup error: {e}")
            return jsonify({'error': 'Failed to perform memory cleanup'}), 500

    @admin_bp.route('/cost_analysis')
    @login_required
    @admin_required
    def admin_cost_analysis():
        """Analyze system usage for cost optimization"""
        try:
            from services.file_manager import FileManager
            from services.cache_manager import get_cache
            import os
            
            file_manager = FileManager()
            cache = get_cache()
            
            # Calculate file storage usage
            temp_files_path = 'temp_excel_files'
            user_scans_path = 'user_wallets_scanned'
            
            temp_files_size = 0
            user_files_size = 0
            
            if os.path.exists(temp_files_path):
                for root, dirs, files in os.walk(temp_files_path):
                    temp_files_size += sum(os.path.getsize(os.path.join(root, file)) for file in files)
            
            if os.path.exists(user_scans_path):
                for root, dirs, files in os.walk(user_scans_path):
                    user_files_size += sum(os.path.getsize(os.path.join(root, file)) for file in files)
            
            # Get cache usage
            cache_stats = cache.get_stats() if cache else {'memory_usage': 0, 'item_count': 0}
            
            # Calculate database usage estimates
            total_scans = WalletScanHistory.query.count()
            total_users = User.query.count()
            
            cost_analysis = {
                'storage': {
                    'temp_files_mb': round(temp_files_size / (1024*1024), 2),
                    'user_files_mb': round(user_files_size / (1024*1024), 2),
                    'total_storage_mb': round((temp_files_size + user_files_size) / (1024*1024), 2)
                },
                'memory': {
                    'cache_usage_mb': round(cache_stats.get('memory_usage', 0) / (1024*1024), 2),
                    'cache_items': cache_stats.get('item_count', 0)
                },
                'database': {
                    'total_scans': total_scans,
                    'total_users': total_users,
                    'estimated_db_size_mb': round((total_scans * 0.5 + total_users * 0.1), 2)  # Rough estimate
                },
                'recommendations': []
            }
            
            # Add cost-saving recommendations
            if cost_analysis['storage']['temp_files_mb'] > 100:
                cost_analysis['recommendations'].append({
                    'type': 'storage',
                    'message': f"High temp file usage ({cost_analysis['storage']['temp_files_mb']} MB). Consider cleanup.",
                    'action': 'cleanup_files',
                    'savings': 'High'
                })
            
            if cost_analysis['memory']['cache_items'] > 1000:
                cost_analysis['recommendations'].append({
                    'type': 'memory',
                    'message': f"High cache usage ({cost_analysis['memory']['cache_items']} items). Consider clearing.",
                    'action': 'clear_cache',
                    'savings': 'Medium'
                })
            
            return jsonify(cost_analysis)
            
        except Exception as e:
            log_error(f"Cost analysis error: {e}")
            return jsonify({'error': 'Failed to analyze costs'}), 500

    # API Key Management Routes
    @admin_bp.route('/api_keys')
    @login_required
    @admin_page_required
    def admin_api_keys():
        """Display API keys management page"""
        try:
            # Get all API keys
            api_keys = WHADApiKey.get_user_keys()
            stats = WHADApiKey.count_by_status()
            stats.update(ApiKeyService.get_api_key_stats(WHADApiKey))
            
            log_info(f"Admin {current_user.username} accessed API keys page")
            return render_template('admin/api_keys.html', api_keys=api_keys, stats=stats)
            
        except Exception as e:
            log_error(f"Admin API keys error: {e}")
            return jsonify({'error': 'Failed to load API keys'}), 500
    
    @admin_bp.route('/api_keys/generate', methods=['POST'])
    @login_required
    @admin_required
    def generate_api_key():
        """Generate a new API key"""
        try:
            data = request.get_json() or {}
            description = data.get('description', '')
            notes = data.get('notes', '')
            
            success, result = ApiKeyService.create_api_key(
                db, WHADApiKey, current_user, description, notes
            )
            
            if success:
                log_info(f"Admin {current_user.username} generated API key: {result[:8]}...")
                return jsonify({
                    'success': True,
                    'key': result,
                    'message': 'API key generated successfully'
                })
            else:
                return jsonify({'success': False, 'error': result}), 400
                
        except Exception as e:
            log_error(f"Generate API key error: {e}")
            return jsonify({'error': 'Failed to generate API key'}), 500
    
    @admin_bp.route('/api_keys/<int:key_id>/revoke', methods=['POST'])
    @login_required
    @admin_required
    def revoke_api_key(key_id):
        """Revoke an API key and deactivate associated user"""
        try:
            api_key = WHADApiKey.query.get(key_id)
            if not api_key:
                return jsonify({'error': 'API key not found'}), 404
            
            if not api_key.is_active:
                return jsonify({'error': 'API key is already revoked'}), 400
            
            # Prevent admin from revoking their own access
            if api_key.used_by and api_key.used_by.id == current_user.id:
                return jsonify({'error': 'You cannot revoke your own API key'}), 403
            
            # Start transaction
            try:
                # Revoke the API key
                api_key.revoke()
                
                # If the key has been used, deactivate the associated user
                if api_key.is_used and api_key.used_by:
                    user = api_key.used_by
                    username = user.username
                    user.deactivate()
                    
                    log_warn(f"Admin {current_user.username} revoked API key {api_key.key[:8]}... and deactivated user {username}")
                    
                    return jsonify({
                        'success': True,
                        'message': f'API key revoked and user {username} deactivated successfully'
                    })
                else:
                    log_info(f"Admin {current_user.username} revoked unused API key {api_key.key[:8]}...")
                    
                    return jsonify({
                        'success': True,
                        'message': 'API key revoked successfully'
                    })
                    
            except Exception as e:
                db.session.rollback()
                raise e
            
        except Exception as e:
            log_error(f"Revoke API key error: {e}")
            return jsonify({'error': 'Failed to revoke API key'}), 500
    
    @admin_bp.route('/api_keys/<int:key_id>/activate', methods=['POST'])
    @login_required
    @admin_required
    def activate_api_key(key_id):
        """Reactivate a revoked API key and associated user"""
        try:
            api_key = WHADApiKey.query.get(key_id)
            if not api_key:
                return jsonify({'error': 'API key not found'}), 404
            
            success, message = api_key.activate()
            if success:
                # If the key has been used, also activate the associated user
                if api_key.is_used and api_key.used_by:
                    user = api_key.used_by
                    username = user.username
                    user.activate()
                    
                    log_info(f"Admin {current_user.username} activated API key {api_key.key[:8]}... and reactivated user {username}")
                    
                    return jsonify({
                        'success': True,
                        'message': f'API key activated and user {username} reactivated successfully'
                    })
                else:
                    log_info(f"Admin {current_user.username} activated API key {api_key.key[:8]}...")
                    
                    return jsonify({
                        'success': True,
                        'message': 'API key activated successfully'
                    })
            else:
                return jsonify({'success': False, 'error': message}), 400
                
        except Exception as e:
            log_error(f"Activate API key error: {e}")
            return jsonify({'error': 'Failed to activate API key'}), 500
    
    @admin_bp.route('/api_keys/<int:key_id>/delete', methods=['DELETE'])
    @login_required
    @admin_required
    def delete_api_key(key_id):
        """Delete an API key and cascade delete all user data"""
        try:
            api_key = WHADApiKey.query.get(key_id)
            if not api_key:
                return jsonify({'error': 'API key not found'}), 404
            
            # Prevent admin from deleting their own access
            if api_key.used_by and api_key.used_by.id == current_user.id:
                return jsonify({'error': 'You cannot delete your own API key'}), 403
            
            # If key is used, we need to cascade delete all user data
            if api_key.is_used and api_key.used_by:
                user = api_key.used_by
                username = user.username
                
                # Use the cascade delete helper
                success, deleted_data = ApiKeyService.cascade_delete_user_data(db, user)
                
                if success:
                    # Now explicitly delete the API key
                    try:
                        db.session.delete(api_key)
                        db.session.commit()
                    except Exception as e:
                        log_warn(f"Failed to delete API key after user deletion: {str(e)}")
                        deleted_data['errors'].append(f"API key deletion: {str(e)}")
                    
                    # Create detailed message about what was deleted
                    details = []
                    if deleted_data['scan_history_count'] > 0:
                        details.append(f"{deleted_data['scan_history_count']} scan records")
                    if deleted_data['dbot_presets_count'] > 0:
                        details.append(f"{deleted_data['dbot_presets_count']} DBot presets")
                    if deleted_data['dbot_tasks_count'] > 0:
                        details.append(f"{deleted_data['dbot_tasks_count']} DBot tasks")
                    if deleted_data['excel_files_count'] > 0:
                        details.append(f"{deleted_data['excel_files_count']} Excel files")
                    
                    details_str = ", ".join(details) if details else "no additional data"
                    
                    log_warn(f"Admin {current_user.username} deleted user {username}, API key, and all associated data: {details_str}")
                    
                    response_data = {
                        'success': True,
                        'message': f'User {username}, API key, and all associated data deleted successfully',
                        'deleted_data': deleted_data
                    }
                    
                    if deleted_data['errors']:
                        response_data['warnings'] = deleted_data['errors']
                    
                    return jsonify(response_data)
                else:
                    return jsonify({
                        'success': False,
                        'error': 'Failed to delete user data completely',
                        'details': deleted_data
                    }), 500
            else:
                # Just delete the unused key
                db.session.delete(api_key)
                db.session.commit()
                
                log_info(f"Admin {current_user.username} deleted unused API key {api_key.key[:8]}...")
                return jsonify({
                    'success': True,
                    'message': 'API key deleted successfully'
                })
                
        except Exception as e:
            log_error(f"Delete API key error: {e}")
            return jsonify({'error': 'Failed to delete API key'}), 500
    
    @admin_bp.route('/users/<int:user_id>')
    @login_required
    @admin_page_required
    def admin_user_detail(user_id):
        """Show detailed user information"""
        try:
            user = User.query.get(user_id)
            if not user:
                return jsonify({'error': 'User not found'}), 404
            
            # Get user's scan history
            scan_history = WalletScanHistory.query.filter_by(user_id=user_id).order_by(
                WalletScanHistory.analyzed_at.desc()
            ).limit(50).all()
            
            # Get user's API key if exists
            api_key = WHADApiKey.query.filter_by(used_by_id=user_id).first()
            
            user_data = user.get_stats()
            user_data['scan_history'] = [{
                'wallet_address': scan.wallet_address,
                'analyzed_at': scan.analyzed_at.isoformat() if scan.analyzed_at else None,
                'time_period': scan.time_period,
                'analysis_success': scan.analysis_success
            } for scan in scan_history]
            user_data['api_key'] = api_key.key if api_key else None
            
            return render_template('admin/user_detail.html', user=user, user_data=user_data)
            
        except Exception as e:
            log_error(f"User detail error: {e}")
            return jsonify({'error': 'Failed to load user details'}), 500

    # TODO: Add more admin routes
    # - toggle_user_status
    # - scan_history
    # - export_data
    # - system_monitoring
    
    return admin_bp 