"""
Watchlist Management Routes
Handles watchlist operations, groups, and performance tracking
"""
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user

from legacy_whad import log_info, log_error


def create_watchlist_routes(db):
    """Create watchlist management routes blueprint"""
    
    # Import models
    from models.user import init_user_model
    User = init_user_model(db)
    
    watchlist_bp = Blueprint('watchlist', __name__)
    
    @watchlist_bp.route('/get_watchlist', methods=['GET'])
    @login_required
    def get_watchlist():
        """Get user's watchlist"""
        try:
            watchlist = current_user.get_watchlist()
            return jsonify({'watchlist': watchlist})
        except Exception as e:
            log_error(f"Error getting watchlist: {e}")
            return jsonify({'error': 'Failed to get watchlist'}), 500
    
    @watchlist_bp.route('/add_to_watchlist', methods=['POST'])
    @login_required
    def add_to_watchlist():
        """Add wallet to watchlist"""
        try:
            data = request.get_json()
            wallet_address = data.get('wallet_address', '').strip()
            name = data.get('name', '').strip()
            group = data.get('group', '').strip()
            
            if not wallet_address:
                return jsonify({'error': 'Wallet address is required'}), 400
            
            success, message = current_user.add_to_watchlist(wallet_address, name, group)
            
            if success:
                return jsonify({'message': message})
            else:
                return jsonify({'error': message}), 400
                
        except Exception as e:
            log_error(f"Error adding to watchlist: {e}")
            return jsonify({'error': 'Failed to add to watchlist'}), 500
    
    # TODO: Add more watchlist routes
    # - remove_from_watchlist
    # - get_groups
    # - create_group
    # - delete_group
    # - bulk_operations
    # - get_watchlist_performance
    
    return watchlist_bp 