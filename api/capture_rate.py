"""
Capture Rate API Routes
Provides endpoints for viewing capture rate statistics
"""
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
import asyncio

from services.capture_rate_service import capture_tracker
from legacy_whad import log_info, log_error
from functools import wraps


def admin_required(f):
    """Decorator to require admin access"""
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated_function


capture_rate_bp = Blueprint('capture_rate', __name__, url_prefix='/api/capture-rate')


@capture_rate_bp.route('/stats', methods=['GET'])
@admin_required
def get_capture_stats():
    """Get capture rate statistics"""
    try:
        time_period = request.args.get('period', '7D')
        action_filter = request.args.get('action', None)
        
        # Run async function
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            stats = loop.run_until_complete(
                capture_tracker.calculate_capture_rates(time_period, action_filter)
            )
        finally:
            loop.close()
        
        log_info(f"Retrieved capture rate stats for period {time_period}")
        return jsonify({
            'success': True,
            'stats': stats
        })
        
    except Exception as e:
        log_error(f"Failed to get capture rate stats: {e}")
        return jsonify({'error': str(e)}), 500


@capture_rate_bp.route('/real-time', methods=['GET'])
@admin_required
def get_real_time_stats():
    """Get real-time capture rate statistics"""
    try:
        # Run async function
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            stats = loop.run_until_complete(
                capture_tracker.get_real_time_stats()
            )
        finally:
            loop.close()
        
        return jsonify({
            'success': True,
            'stats': stats
        })
        
    except Exception as e:
        log_error(f"Failed to get real-time stats: {e}")
        return jsonify({'error': str(e)}), 500


@capture_rate_bp.route('/track', methods=['POST'])
@login_required
def track_custom_action():
    """Track a custom action for capture rate"""
    try:
        data = request.get_json()
        action_type = data.get('action_type')
        wallet_id = data.get('wallet_id', '')
        metadata = data.get('metadata', {})
        session_id = data.get('session_id') or request.headers.get('X-Session-Id')
        
        if not action_type:
            return jsonify({'error': 'action_type is required'}), 400
        
        # Track the action
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            success = loop.run_until_complete(
                capture_tracker.track_action(
                    user_id=str(current_user.id),
                    wallet_id=wallet_id,
                    action_type=action_type,
                    success=True,
                    metadata=metadata,
                    session_id=session_id
                )
            )
        finally:
            loop.close()
        
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Failed to track action'}), 500
            
    except Exception as e:
        log_error(f"Failed to track custom action: {e}")
        return jsonify({'error': str(e)}), 500