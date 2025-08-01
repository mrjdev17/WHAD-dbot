"""
Dashboard Routes
Handles main dashboard pages and navigation
"""
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user

from legacy_whad import log_info


def create_dashboard_routes(db):
    """Create dashboard routes blueprint"""
    
    dashboard_bp = Blueprint('dashboard', __name__)
    
    @dashboard_bp.route('/')
    @login_required
    def index():
        """Main dashboard page"""
        log_info(f"User {current_user.username} accessed main dashboard")
        return render_template('index.html')
    
    @dashboard_bp.route('/watchlist')
    @login_required
    def watchlist_page():
        """Watchlist management page"""
        log_info(f"User {current_user.username} accessed watchlist page")
        return render_template('watchlist.html')
    
    @dashboard_bp.route('/history')
    @login_required
    def history_page():
        """Analysis history page"""
        log_info(f"User {current_user.username} accessed history page")
        return render_template('history.html')
    
    @dashboard_bp.route('/health')
    def health_check():
        """Health check endpoint for monitoring"""
        try:
            # Basic health check
            status = {
                'status': 'healthy',
                'timestamp': '2025-01-27T10:00:00Z',
                'version': '2.0.0',
                'services': {
                    'database': 'connected',
                    'analysis_engine': 'operational',
                    'file_system': 'accessible'
                }
            }
            
            # Test database connection
            try:
                db.session.execute(db.text('SELECT 1'))
                status['services']['database'] = 'connected'
            except Exception as e:
                status['services']['database'] = f'error: {str(e)}'
                status['status'] = 'degraded'
            
            return jsonify(status), 200 if status['status'] == 'healthy' else 503
            
        except Exception as e:
            return jsonify({
                'status': 'unhealthy',
                'error': str(e),
                'timestamp': '2025-01-27T10:00:00Z'
            }), 500
    
    return dashboard_bp 