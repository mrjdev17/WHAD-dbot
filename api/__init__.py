"""
API Routes Package
Modular API routes for WHAD application
"""
from flask import Blueprint

from .multi_wallet_v2 import multi_wallet_v2_bp

blueprints = [multi_wallet_v2_bp]


def register_blueprints(app):
    for bp in blueprints:
        app.register_blueprint(bp)

def create_api_routes(app, db, login_manager):
    """Create and register all API route blueprints"""
    
    # Import route modules
    from .auth import create_auth_routes
    from .wallet import create_wallet_routes
    from .watchlist import create_watchlist_routes
    from .admin import create_admin_routes
    from .dashboard import create_dashboard_routes
    from .dbot import create_dbot_routes
    from .market import market_bp
    from .capture_rate import capture_rate_bp
    from .system import system_bp
    
    # Create route blueprints
    auth_bp = create_auth_routes(db, login_manager)
    wallet_bp = create_wallet_routes(db)
    watchlist_bp = create_watchlist_routes(db)
    admin_bp = create_admin_routes(db)
    dashboard_bp = create_dashboard_routes(db)
    dbot_bp = create_dbot_routes(db)
    
    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(wallet_bp)
    app.register_blueprint(watchlist_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(dbot_bp)
    app.register_blueprint(market_bp, url_prefix='/api/market')
    app.register_blueprint(capture_rate_bp)
    app.register_blueprint(system_bp)
    
    return {
        'auth': auth_bp,
        'wallet': wallet_bp,
        'watchlist': watchlist_bp,
        'admin': admin_bp,
        'dashboard': dashboard_bp,
        'dbot': dbot_bp,
        'market': market_bp,
        'capture_rate': capture_rate_bp
    } 