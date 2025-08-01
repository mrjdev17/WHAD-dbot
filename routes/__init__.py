"""
WHAD Analytics - Routes Package
Organizes Flask blueprints for better code structure
"""

from flask import Blueprint

# Import all blueprints
from .auth import auth_bp
from .dashboard import dashboard_bp
from .watchlist import watchlist_bp
from .admin import admin_bp
from .api import api_bp

def register_blueprints(app):
    """Register all blueprints with the Flask app"""
    
    # Authentication routes
    app.register_blueprint(auth_bp, url_prefix='/auth')
    
    # Main application routes
    # app.register_blueprint(dashboard_bp, url_prefix='/dashboard')  # Disabled - using main app routes
    
    # Watchlist management
    app.register_blueprint(watchlist_bp, url_prefix='/watchlist')
    
    # Admin panel
    app.register_blueprint(admin_bp, url_prefix='/admin')
    
    # API endpoints
    app.register_blueprint(api_bp, url_prefix='/api')

__all__ = [
    'auth_bp', 
    'dashboard_bp', 
    'watchlist_bp', 
    'admin_bp', 
    'api_bp',
    'register_blueprints'
] 