"""
System Monitoring API Routes
Provides endpoints for system health and monitoring
"""
from flask import Blueprint, jsonify
from flask_login import login_required, current_user
from functools import wraps

from services.memory_management_service import resource_manager, leak_detector
from services.rate_limiter_service import rate_limiter
from services.request_deduplication_service import request_deduplicator
from legacy_whad import log_info


def admin_required(f):
    """Decorator to require admin access"""
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated_function


system_bp = Blueprint('system', __name__, url_prefix='/api/system')


@system_bp.route('/health', methods=['GET'])
def health_check():
    """Basic health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'WHAD Analytics'
    })


@system_bp.route('/memory', methods=['GET'])
@admin_required
def memory_status():
    """Get memory usage statistics"""
    try:
        memory_stats = resource_manager.get_memory_stats()
        leak_report = leak_detector.check_memory_growth()
        
        return jsonify({
            'success': True,
            'memory': memory_stats,
            'leak_detection': leak_report
        })
    except Exception as e:
        log_info(f"Error getting memory status: {e}")
        return jsonify({'error': str(e)}), 500


@system_bp.route('/memory/cleanup', methods=['POST'])
@admin_required
def force_memory_cleanup():
    """Force memory cleanup"""
    try:
        collected = resource_manager.force_cleanup()
        
        return jsonify({
            'success': True,
            'objects_collected': collected,
            'message': f'Forced cleanup collected {collected} objects'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@system_bp.route('/cache/stats', methods=['GET'])
@admin_required
def cache_statistics():
    """Get cache statistics"""
    try:
        stats = {
            'request_deduplication': request_deduplicator.get_stats(),
            'rate_limiter': rate_limiter.get_stats()
        }
        
        return jsonify({
            'success': True,
            'cache_stats': stats
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@system_bp.route('/cache/clear', methods=['POST'])
@admin_required  
def clear_caches():
    """Clear all caches"""
    try:
        request_deduplicator.clear_all()
        
        # Clear rate limiter states
        for endpoint in ['gmgn_api', 'wallet_fetch', 'market_data']:
            rate_limiter.reset_endpoint(endpoint)
        
        return jsonify({
            'success': True,
            'message': 'All caches cleared'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500