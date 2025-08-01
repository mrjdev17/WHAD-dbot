from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import asyncio
import os
import time
import threading
from datetime import datetime, timedelta, timezone
import traceback
import json
import pytz
from functools import wraps
from typing import Optional, Dict
import hashlib
from collections import OrderedDict
from sqlalchemy import text
from sqlalchemy import inspect

# Import existing WHAD functionality
from legacy_whad import (
    WalletPaginator, calculate_metrics, format_results_as_dict,
    calculate_wallet_score_and_labels, generate_excel_analysis_file,
    sanitize_username_for_filename, log_info, log_error, log_warn,
    run_blocking, WalletClassification
)

# Import core modules
from core.config import get_config
from core.validation import validate_wallet_address, validate_time_period, ValidationError
from core.error_handling import (
    WHADException, NetworkError, APIError, RateLimitError,
    retry_with_backoff, handle_api_errors, safe_execution,
    WALLET_FETCH_RETRY_CONFIG, RetryHandler
)
from core.data_models import AnalysisResult, WalletMetrics, WalletScore
from services.gmgn_api_service import fetch_wallet_gmgn_data

from services.file_manager import FileManager

app = Flask(__name__)

# Shared file manager (Excel uploads)
app.config['FILE_MANAGER'] = FileManager(upload_folder='temp_excel_files')

# Register modular API blueprints (v2 and others)
try:
    from api import register_blueprints
    register_blueprints(app)
except ImportError:
    pass

# DBot API blueprint will be registered after database initialization

# Secret key configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'whad-secret-key-change-in-production')

# For production, ensure we have a proper secret key
if not os.environ.get('SECRET_KEY') and os.environ.get('RAILWAY_ENVIRONMENT'):
    import secrets
    app.config['SECRET_KEY'] = secrets.token_hex(32)
    log_warn("Generated random SECRET_KEY for production. Set SECRET_KEY environment variable!")

# Database configuration - supports both local SQLite and Railway PostgreSQL
DATABASE_URL = os.environ.get('DATABASE_URL')
if DATABASE_URL:
    # Railway PostgreSQL (or other cloud database)
    if DATABASE_URL.startswith('postgres://'):
        DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
    log_info("Using cloud database (PostgreSQL)")
else:
    # Local development with SQLite
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///whad_users.db'
    log_info("Using local SQLite database")

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize extensions
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access WHAD Analytics.'
login_manager.login_message_category = 'info'

# Load configuration
config = get_config()
config.ensure_directories()

# Configure upload folder
UPLOAD_FOLDER = 'temp_excel_files'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# Admin credentials from environment variables
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")  # Default fallback
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "asdfghjkl")  # Hardcoded for local testing

# Import memory management
from services.memory_management_service import resource_manager

# File cleanup system
def schedule_file_deletion(file_path, delay_minutes=30):
    """Schedule a file for deletion after specified delay"""
    # Use memory management service
    resource_manager.schedule_file_cleanup(file_path, delay_seconds=delay_minutes * 60)
    log_info(f"⏰ Scheduled deletion of {os.path.basename(file_path)} in {delay_minutes} minutes")

def delete_file_immediately(file_path):
    """Delete file immediately after download"""
    # Use memory management service with 2 second delay
    resource_manager.schedule_file_cleanup(file_path, delay_seconds=2)

# -----------------------------------------------------------------------------
# Use shared model definitions (avoids duplicate SQLAlchemy mappers)
# -----------------------------------------------------------------------------
from models.user import init_user_model  # noqa: E402  (import after db is created)
from models.wallet_scan import init_wallet_scan_model  # noqa: E402
from models.whad_api_key import init_whad_api_key_model  # noqa: E402

# Initialize/obtain singleton models
User = init_user_model(db)
WalletScanHistory = init_wallet_scan_model(db)
WHADApiKey = init_whad_api_key_model(db)

# Legacy inline User model (kept only for reference). Renamed to avoid SQLAlchemy mapper collision.
class UserLegacy(UserMixin, db.Model):
    __tablename__ = 'user_legacy'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_team = db.Column(db.Boolean, default=False, nullable=False)  # Team role support
    last_login = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    
    # Team features
    discord_webhook_url = db.Column(db.Text)  # Discord webhook URL for team members
    
    # Future features preparation
    proxies = db.Column(db.Text)  # JSON string of proxy list
    watchlist = db.Column(db.Text)  # JSON string of watchlisted wallets
    wallet_groups = db.Column(db.Text)  # JSON string of wallet groups
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_administrator(self):
        """Check if user is an admin"""
        return self.is_admin
    
    def make_admin(self):
        """Make user an admin"""
        self.is_admin = True
        db.session.commit()
    
    def remove_admin(self):
        """Remove admin privileges"""
        self.is_admin = False
        db.session.commit()
    
    def is_team_member(self):
        """Check if user is a team member (admins are team members by default)"""
        return self.is_admin or self.is_team
    
    def make_team(self):
        """Grant team member privileges"""
        self.is_team = True
        db.session.commit()
    
    def remove_team(self):
        """Remove team member privileges"""
        self.is_team = False
        self.discord_webhook_url = None  # Clear webhook when removing team role
        db.session.commit()
    
    def set_discord_webhook(self, webhook_url):
        """Set Discord webhook URL (admins are allowed)"""
        if self.is_team or self.is_admin:
            self.discord_webhook_url = webhook_url
            db.session.commit()
            return True
        return False
    
    def get_discord_webhook(self):
        """Return webhook for team member or admin"""
        return self.discord_webhook_url if (self.is_team or self.is_admin) else None
    
    def deactivate(self):
        """Deactivate user account"""
        self.is_active = False
        db.session.commit()
    
    def activate(self):
        """Activate user account"""
        self.is_active = True
        db.session.commit()
    
    def update_last_login(self):
        """Update last login timestamp"""
        self.last_login = datetime.now(timezone.utc)
        db.session.commit()
    
    def get_stats(self):
        """Get user statistics"""
        watchlist = self.get_watchlist()
        groups = self.get_groups()
        proxies = self.get_proxies()
        
        return {
            'total_wallets': len(watchlist),
            'total_groups': len(groups),
            'total_proxies': len(proxies),
            'account_age_days': (datetime.now(timezone.utc) - self.created_at).days,
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'is_active': self.is_active,
            'is_admin': self.is_admin,
            'is_team': self.is_team,
            'has_discord_webhook': bool(self.discord_webhook_url)
        }
    
    def get_proxies(self):
        if self.proxies:
            return json.loads(self.proxies)
        return []
    
    def set_proxies(self, proxy_list):
        self.proxies = json.dumps(proxy_list)
    
    def get_groups(self):
        """Get user's custom groups"""
        if self.wallet_groups:
            return json.loads(self.wallet_groups)
        return []
    
    def set_groups(self, groups_list):
        """Set user's custom groups"""
        self.wallet_groups = json.dumps(groups_list)
    
    def get_watchlist(self):
        if self.watchlist:
            return json.loads(self.watchlist)
        return []
    
    def add_to_watchlist(self, wallet_address, name=None, group=''):
        watchlist = self.get_watchlist()
        
        # Check if wallet already exists
        for existing in watchlist:
            if existing.get('address') == wallet_address:
                # Update existing entry
                existing['name'] = name or existing.get('name', f"Wallet {wallet_address[:8]}...")
                existing['group'] = group
                existing['updated_at'] = datetime.now(timezone.utc).isoformat()
                self.watchlist = json.dumps(watchlist)
                db.session.commit()
                return
        
        # Add new entry
        wallet_entry = {
            'address': wallet_address,
            'name': name or f"Wallet {wallet_address[:8]}...",
            'added_at': datetime.now(timezone.utc).isoformat(),
            'group': group,
            'last_analyzed': None,
            'analysis_count': 0
        }
        watchlist.append(wallet_entry)
        self.watchlist = json.dumps(watchlist)
        db.session.commit()

# Admin decorator
def admin_required(f):
    """Decorator to require admin privileges"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check if admin functionality is disabled
        if globals().get('ADMIN_DISABLED', False):
            flash('Admin functionality disabled - ADMIN_PASSWORD not set', 'error')
            return redirect(url_for('index'))
            
        if not current_user.is_authenticated:
            return redirect(url_for('login'))
        if not current_user.is_administrator():
            flash('Access denied. Admin privileges required.', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

class WalletAnalysisError(WHADException):
    """Specific error for wallet analysis failures"""
    pass

class ImprovedWalletAnalyzer:
    """Improved wallet analyzer with error handling, validation, and progress tracking"""
    
    def __init__(self):
        self.retry_handler = RetryHandler(WALLET_FETCH_RETRY_CONFIG)
    
    @handle_api_errors
    @retry_with_backoff(max_retries=3, base_delay=1.0, retryable_errors=[NetworkError, APIError])
    async def fetch_wallet_data(self, wallet_address: str, time_period: str) -> list:
        """Fetch wallet data with proper error handling and retries"""
        log_info(f"Starting wallet data fetch for {wallet_address[:8]}... | Period: {time_period}")
        
        try:
            paginator = WalletPaginator(
                wallet_address, 
                time_period=time_period, 
                verbose=config.logging.verbose
            )
            
            raw_data = await run_blocking(paginator.fetch_all)
            
            if not raw_data:
                raise WalletAnalysisError(f"No data found for wallet {wallet_address}")
            
            log_info(f"Wallet data fetch completed: {len(raw_data)} records")
            return raw_data
            
        except Exception as e:
            log_error(f"Failed to fetch wallet data: {e}")
            raise
    
    async def analyze_wallet(self, wallet_address: str, time_period: str, username: str = "user") -> AnalysisResult:
        """Complete wallet analysis with structured error handling"""
        
        # Step 1: Validate inputs
        is_valid_wallet, wallet_error = validate_wallet_address(wallet_address)
        if not is_valid_wallet:
            raise ValidationError(f"Invalid wallet address: {wallet_error}")
        
        is_valid_period, period_error = validate_time_period(time_period)
        if not is_valid_period:
            raise ValidationError(f"Invalid time period: {period_error}")
        
        log_info(f"Starting wallet analysis for {wallet_address[:8]}... | Period: {time_period}")
        
        try:
            # Step 2: Fetch raw data
            raw_data = await self.fetch_wallet_data(wallet_address, time_period)
            
            # Step 3: Calculate metrics
            log_info(f"Processing trading data: {len(raw_data)} positions")
            metrics = await run_blocking(calculate_metrics, raw_data)
            
            if metrics.get('total_token_positions', 0) == 0 and metrics.get('num_open_positions_with_cost', 0) == 0:
                raise WalletAnalysisError("No PnL-tracked trades or open positions found")
            
            # Step 4: Format results and calculate scores
            log_info(f"Computing wallet score for {metrics.get('total_token_positions', 0)} trades")
            summary_dict = await run_blocking(format_results_as_dict, metrics, wallet_address, time_period)
            score_info = await run_blocking(calculate_wallet_score_and_labels, summary_dict, time_period)
            summary_dict.update(score_info)
            
            # Step 4.5: Add ATH analysis to raw_data before TP calculation
            # Skip ATH analysis for now - it needs proper integration
            # The ATH analysis should happen in legacy_whad.py where it has access to all required data
            log_info("Skipping ATH pre-analysis for TP calculation - will use legacy flow")
            
            # Step 4.6: Calculate TP recommendations with ATH-enriched data
            log_info("Calculating TP recommendations...")
            from legacy_whad import calculate_advanced_tp_recommendations
            tp_recommendations = await run_blocking(calculate_advanced_tp_recommendations, summary_dict, raw_data, wallet_address)
            summary_dict['tp_recommendations'] = tp_recommendations
            
            # Step 5: Generate Excel file
            excel_file = None
            try:
                log_info("Generating Excel report...")
                timestamp = int(time.time())
                filename = f"whad_analysis_{username}_{wallet_address[:8]}_{timestamp}.xlsx"
                excel_path = os.path.join(UPLOAD_FOLDER, filename)
                
                await run_blocking(generate_excel_analysis_file, summary_dict, raw_data, excel_path)
                excel_file = filename
                log_info(f"Excel file generated: {filename}")
                
            except Exception as viz_error:
                log_warn(f"Failed to generate Excel file: {viz_error}")
                # Continue without Excel file
            
            log_info(f"Wallet analysis completed successfully. Score: {summary_dict.get('copyability_score', 0)}")
            
            # Create structured result
            result = AnalysisResult(
                wallet_address=wallet_address,
                time_period=time_period,
                analysis_date=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                metrics=WalletMetrics.from_dict(summary_dict),
                score=WalletScore.from_dict(score_info),
                excel_file_path=excel_file
            )
            
            # Store original summary_dict for TP recommendations and raw data for processing
            result.original_summary_dict = summary_dict
            result.raw_data = raw_data
            
            # Fetch GMGN data concurrently
            gmgn_data = await fetch_wallet_gmgn_data(wallet_address, time_period)
            result.gmgn_data = gmgn_data
            
            return result
            
        except Exception as e:
            log_error(f"Wallet analysis failed: {e}")
            raise

def validate_solana_wallet(address):
    """Validate Solana wallet address"""
    if not address:
        return False
    
    # Basic validation - Solana addresses are base58 encoded and typically 32-44 characters
    if len(address) < 32 or len(address) > 44:
        return False
    
    # Check for valid base58 characters
    valid_chars = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    return all(c in valid_chars for c in address)

def generate_group_color(index):
    """Generate a color for a group based on its index"""
    colors = [
        '#3b82f6',  # Blue
        '#10b981',  # Green
        '#f59e0b',  # Yellow
        '#ef4444',  # Red
        '#8b5cf6',  # Purple
        '#06b6d4',  # Cyan
        '#f97316',  # Orange
        '#84cc16',  # Lime
        '#ec4899',  # Pink
        '#6366f1',  # Indigo
    ]
    return colors[index % len(colors)]

async def analyze_wallet_async(wallet_address, time_period, username="user"):
    """Optimized wallet analysis for web interface"""
    try:
        log_info(f"Starting analysis for wallet: {wallet_address[:8]}...")
        
        # Initialize analyzer
        analyzer = ImprovedWalletAnalyzer()
        
        # Perform analysis
        result = await analyzer.analyze_wallet(wallet_address, time_period, username)
        
        # Convert result to dictionary format for web response
        summary_dict = result.metrics.to_dict()
        
        # Add score information
        score_dict = result.score.to_dict()
        summary_dict.update(score_dict)
        
        # Add TP recommendations if available (from the original summary_dict)
        if hasattr(result, 'original_summary_dict') and 'tp_recommendations' in result.original_summary_dict:
            summary_dict['tp_recommendations'] = result.original_summary_dict['tp_recommendations']
        
        # Include GMGN data in summary if available (sol balance, tags)
        if hasattr(result, 'gmgn_data') and isinstance(result.gmgn_data, dict):
            summary_dict['gmgn_data'] = result.gmgn_data
        
        return {
            'summary': summary_dict,
            'result': result,
            'excel_file': result.excel_file_path
        }, None
        
    except ValidationError as ve:
        log_warn(f"Validation error: {str(ve)}")
        return None, f"Validation Error: {str(ve)}"
        
    except WalletAnalysisError as wae:
        log_warn(f"Analysis error: {str(wae)}")
        return None, f"Analysis Error: {str(wae)}"
        
    except RateLimitError as rle:
        log_warn(f"Rate limit exceeded")
        retry_message = f" Please try again in {rle.retry_after}s." if rle.retry_after else ""
        return None, f"Rate limit exceeded.{retry_message}"
        
    except NetworkError as ne:
        log_error(f"Network error: {str(ne)}")
        return None, "Network error occurred. Please try again later."
        
    except Exception as e:
        log_error(f"Analysis failed: {str(e)}")
        traceback.print_exc()
        return None, f"An unexpected error occurred: {str(e)}"

# Authentication Routes
@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        api_key = data.get('api_key', '').strip()
        
        # Validation
        if not username or len(username) < 3:
            return jsonify({'error': 'Username must be at least 3 characters long'}), 400
        
        if not password or len(password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters long'}), 400
        
        if not api_key:
            return jsonify({'error': 'API key is required for registration'}), 400
        
        # Check if username already exists
        if User.query.filter_by(username=username).first():
            return jsonify({'error': 'Username already exists'}), 400
        
        # Validate API key
        is_valid, result = WHADApiKey.validate_key(api_key)
        if not is_valid:
            log_warn(f"Invalid API key attempt for registration: {api_key[:8]}...")
            return jsonify({'error': result}), 400
        
        # result is the api_key object when valid
        api_key_obj = result
        
        # Create new user
        user = User(username=username)
        user.set_password(password)
        
        # Begin transaction to ensure atomicity
        try:
            db.session.add(user)
            db.session.flush()  # Get user ID without committing
            
            # Mark API key as used
            success, message = api_key_obj.use_key(user)
            if not success:
                db.session.rollback()
                return jsonify({'error': message}), 400
            
            # Commit the transaction
            db.session.commit()
            
            # Auto-login the newly registered user
            login_user(user)
            
            log_info(f"New user registered and logged in: {username} with API key: {api_key[:8]}...")
            return jsonify({'success': True, 'message': 'Registration successful! Logging you in...', 'redirect': '/'})
            
        except Exception as e:
            db.session.rollback()
            log_error(f"Registration error: {e}")
            return jsonify({'error': 'Registration failed. Please try again.'}), 500
    
    return render_template('auth.html', mode='register')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login with admin support"""
    if current_user.is_authenticated:
        # Check if this is an AJAX/JSON request
        if request.is_json or request.headers.get('Content-Type') == 'application/json':
            return jsonify({'success': True, 'message': 'Already logged in', 'redirect': '/'})
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        
        if not username or not password:
            return jsonify({'error': 'Username and password are required'}), 400
        
        # Check for admin credentials first
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            # Create or get admin user
            admin_user = User.query.filter_by(username=ADMIN_USERNAME).first()
            if not admin_user:
                admin_user = User(username=ADMIN_USERNAME, is_admin=True)
                admin_user.set_password(ADMIN_PASSWORD)
                db.session.add(admin_user)
                db.session.commit()
            else:
                # Ensure admin status
                if not admin_user.is_admin:
                    admin_user.make_admin()
            
            admin_user.update_last_login()
            login_user(admin_user)
            log_info(f"Admin logged in: {username}")
            return jsonify({'success': True, 'message': 'Admin login successful! Welcome to GOD Mode.', 'redirect': '/'})
        
        # Regular user authentication
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            if not user.is_active:
                return jsonify({'error': 'Your account has been deactivated. Please contact an administrator.'}), 403
            
            user.update_last_login()
            login_user(user)
            log_info(f"User logged in: {username}")
            return jsonify({'success': True, 'message': 'Login successful!', 'redirect': '/'})
        else:
            return jsonify({'error': 'Invalid username or password'}), 401
    
    return render_template('auth.html', mode='login')

@app.route('/logout')
@login_required
def logout():
    """User logout"""
    username = current_user.username
    logout_user()
    log_info(f"User logged out: {username}")
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    """Main page - requires authentication"""
    return render_template('index.html', user=current_user)

@app.route('/analyze', methods=['POST'])
@login_required
def analyze_wallet():
    """Analyze wallet endpoint - requires authentication"""
    try:
        data = request.get_json()
        wallet_address = data.get('wallet_address', '').strip()
        time_period = data.get('time_period', '30d')
        
        # Validate inputs
        if not wallet_address:
            return jsonify({'error': 'Wallet address is required'}), 400
        
        if not validate_solana_wallet(wallet_address):
            return jsonify({'error': 'Invalid Solana wallet address'}), 400
        
        if time_period not in ['7d', '14d', '30d']:
            return jsonify({'error': 'Invalid time period. Must be 7d, 14d, or 30d'}), 400
        
        # Run analysis
        log_info(f"Starting analysis for user {current_user.username}, wallet {wallet_address[:8]}...")
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result, error = loop.run_until_complete(
                analyze_wallet_async(wallet_address, time_period, current_user.username)
            )
        except Exception as e:
            log_error(f"Exception in analyze route: {str(e)}")
            traceback.print_exc()
            return jsonify({'error': f'Analysis failed: {str(e)}'}), 500
        finally:
            loop.close()
        
        if error:
            log_error(f"Analysis returned error: {error}")
            
            # Save failed scan history
            try:
                scan_record = WalletScanHistory(
                    wallet_address=wallet_address,
                    user_id=current_user.id,
                    username=current_user.username,
                    time_period=time_period,
                    scan_timestamp=datetime.now(timezone.utc),
                    analysis_success=False,
                    error_message=str(error)
                )
                db.session.add(scan_record)
                db.session.commit()
                log_info(f"Saved failed scan history for {current_user.username}: {wallet_address[:8]}...")
            except Exception as e:
                log_warn(f"Failed to save failed scan history: {e}")
            
            return jsonify({'error': error}), 400
        
        if not result:
            return jsonify({'error': 'No data found for this wallet'}), 404
        
        # Extract trade data for tables
        analysis_result = result.get('result')
        trades_data = []
        positions_data = []
        
        if analysis_result and hasattr(analysis_result, 'raw_data'):
            # Process trades data using the same functions as Excel generation
            try:
                from legacy_whad import _process_trades_for_excel, _process_open_positions_for_excel
                processed_trades = _process_trades_for_excel(analysis_result.raw_data, wallet_address)
                processed_positions = _process_open_positions_for_excel(analysis_result.raw_data)
                trades_data = processed_trades or []
                positions_data = processed_positions or []
            except Exception as e:
                log_warn(f"Failed to process trade data: {e}")
        else:
            log_warn("No raw_data found in analysis result for trade processing")
        
        # Schedule Excel file for auto-deletion after 30 minutes if not downloaded
        if result.get('excel_file'):
            excel_file_path = os.path.join(UPLOAD_FOLDER, result['excel_file'])
            schedule_file_deletion(excel_file_path, delay_minutes=30)

        # Save scan history
        try:
            summary = result['summary']
            # Get GMGN data from summary or result object
            gmgn_data = summary.get('gmgn_data')
            if not gmgn_data:
                # Try to get from result object as fallback
                result_obj = result.get('result')
                if hasattr(result_obj, 'gmgn_data'):
                    gmgn_data = result_obj.gmgn_data
                elif hasattr(result_obj, '_gmgn_data'):
                    gmgn_data = result_obj._gmgn_data
            
            # Log GMGN data status for debugging
            if gmgn_data:
                log_info(f"GMGN data found - SOL: {gmgn_data.get('sol_balance', 0)}, Tags: {gmgn_data.get('tags', [])}")
            else:
                log_warn(f"No GMGN data found for wallet {wallet_address[:8]}...")
            scan_record = WalletScanHistory(
                wallet_address=wallet_address,
                user_id=current_user.id,
                username=current_user.username,
                time_period=time_period,
                scan_timestamp=datetime.now(timezone.utc),
                pnl=float(summary.get('net_pnl_sum_components_usd', 0) or 0),
                roi=float(summary.get('overall_roi', 0) or 0),
                total_trades=int(summary.get('total_tokens_traded', 0) or 0),
                wins=int(summary.get('winning_trades', 0) or 0),
                losses=int(summary.get('losing_trades', 0) or 0),
                win_rate=float(summary.get('winrate', 0) or 0),
                score=float(summary.get('copyability_score', 0) or 0),
                median_roi=float(summary.get('median_trade_roi', 0) or 0),
                avg_roi=float(summary.get('avg_trade_roi', 0) or 0),
                median_hold_time=float(summary.get('median_hold_time_mins', 0) or 0),
                entry_mcap=float(summary.get('median_market_cap', 0) or 0),
                analysis_success=True,
                excel_filename=result['excel_file']
            )
            db.session.add(scan_record)
            db.session.commit()
            log_info(f"Saved scan history for {current_user.username}: {wallet_address[:8]}...")
        except Exception as e:
            log_warn(f"Failed to save scan history: {e}")
            # Don't let scan history save failure break the analysis response

        return jsonify({
            'success': True,
            'data': result['summary'],
            'excel_file': result['excel_file'],
            'trades_data': trades_data,
            'positions_data': positions_data,
            'wallet_address': wallet_address,  # For watchlist functionality
            'gmgn_data': gmgn_data
        })
        
    except Exception as e:
        log_error(f"Analyze endpoint error: {str(e)}")
        traceback.print_exc()
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/add_to_watchlist', methods=['POST'])
@login_required
def add_to_watchlist():
    """Add wallet to user's watchlist"""
    try:
        data = request.get_json()
        wallet_address = data.get('wallet_address', '').strip()
        wallet_name = data.get('name', '').strip()
        
        if not wallet_address:
            return jsonify({'error': 'Wallet address is required'}), 400
        
        wallet_group = data.get('group', 'default')
        current_user.add_to_watchlist(wallet_address, wallet_name, wallet_group)
        log_info(f"Wallet added to watchlist by {current_user.username}: {wallet_address[:8]}... (Group: {wallet_group})")
        
        return jsonify({'success': True, 'message': 'Wallet added to watchlist!'})
        
    except Exception as e:
        log_error(f"Add to watchlist error: {str(e)}")
        return jsonify({'error': 'Failed to add to watchlist'}), 500

@app.route('/add_proxy', methods=['POST'])
@login_required
def add_proxy():
    """Add a new proxy to user's list"""
    try:
        data = request.get_json()
        proxy_url = data.get('proxy_url', '').strip()
        
        if not proxy_url:
            return jsonify({'error': 'Proxy URL is required'}), 400
        
        # Basic validation
        if not proxy_url.startswith(('http://', 'https://')):
            return jsonify({'error': 'Proxy URL must start with http:// or https://'}), 400
        
        # Get current proxies
        proxies = current_user.get_proxies()
        
        # Check if proxy already exists
        for proxy in proxies:
            if proxy.get('url') == proxy_url:
                return jsonify({'error': 'Proxy already exists'}), 400
        
        # Add new proxy
        new_proxy = {
            'url': proxy_url,
            'status': 'unknown',
            'added_at': datetime.now(timezone.utc).isoformat(),
            'last_used': None,
            'success_count': 0,
            'failure_count': 0
        }
        
        proxies.append(new_proxy)
        current_user.set_proxies(proxies)
        db.session.commit()
        
        log_info(f"Proxy added by {current_user.username}: {proxy_url}")
        return jsonify({'success': True, 'message': 'Proxy added successfully!'})
        
    except Exception as e:
        log_error(f"Add proxy error: {str(e)}")
        return jsonify({'error': 'Failed to add proxy'}), 500

@app.route('/remove_proxy', methods=['POST'])
@login_required
def remove_proxy():
    """Remove a proxy from user's list"""
    try:
        data = request.get_json()
        proxy_index = data.get('proxy_index')
        
        if proxy_index is None:
            return jsonify({'error': 'Proxy index is required'}), 400
        
        # Get current proxies
        proxies = current_user.get_proxies()
        
        if proxy_index < 0 or proxy_index >= len(proxies):
            return jsonify({'error': 'Invalid proxy index'}), 400
        
        # Remove proxy
        removed_proxy = proxies.pop(proxy_index)
        current_user.set_proxies(proxies)
        db.session.commit()
        
        log_info(f"Proxy removed by {current_user.username}: {removed_proxy.get('url', 'unknown')}")
        return jsonify({'success': True, 'message': 'Proxy removed successfully!'})
        
    except Exception as e:
        log_error(f"Remove proxy error: {str(e)}")
        return jsonify({'error': 'Failed to remove proxy'}), 500

@app.route('/get_watchlist', methods=['GET'])
@login_required
def get_watchlist():
    """Get user's watchlist"""
    try:
        watchlist = current_user.get_watchlist()
        return jsonify({'success': True, 'watchlist': watchlist})
    except Exception as e:
        log_error(f"Get watchlist error: {str(e)}")
        return jsonify({'error': 'Failed to get watchlist'}), 500

@app.route('/remove_from_watchlist', methods=['POST'])
@login_required
def remove_from_watchlist():
    """Remove a wallet from user's watchlist"""
    try:
        data = request.get_json()
        wallet_index = data.get('wallet_index')
        
        if wallet_index is None:
            return jsonify({'error': 'Wallet index is required'}), 400
        
        # Get current watchlist
        watchlist = current_user.get_watchlist()
        
        if wallet_index < 0 or wallet_index >= len(watchlist):
            return jsonify({'error': 'Invalid wallet index'}), 400
        
        # Remove wallet
        removed_wallet = watchlist.pop(wallet_index)
        current_user.watchlist = json.dumps(watchlist)
        db.session.commit()
        
        log_info(f"Wallet removed from watchlist by {current_user.username}: {removed_wallet.get('address', 'unknown')[:8]}...")
        return jsonify({'success': True, 'message': 'Wallet removed from watchlist!'})
        
    except Exception as e:
        log_error(f"Remove from watchlist error: {str(e)}")
        return jsonify({'error': 'Failed to remove from watchlist'}), 500

@app.route('/watchlist')
@login_required
def watchlist_page():
    """Dedicated watchlist management page"""
    return render_template('watchlist.html', user=current_user)

@app.route('/history')
@login_required
def history_page():
    """Dedicated scan history page"""
    return render_template('history.html', user=current_user)

@app.route('/get_recent_scans', methods=['GET'])
@login_required
def get_recent_scans():
    """Get recently scanned wallets for the current user"""
    try:
        limit = request.args.get('limit', 16, type=int)
        limit = min(limit, 16)  # Cap at 16 as requested
        
        recent_scans = WalletScanHistory.query.filter_by(
            user_id=current_user.id
        ).order_by(
            WalletScanHistory.scan_timestamp.desc()
        ).limit(limit).all()
        
        scans_data = []
        for scan in recent_scans:
            scan_dict = scan.to_dict()
            # Add relative time
            scan_timestamp = scan.scan_timestamp
            if scan_timestamp.tzinfo is None:
                scan_timestamp = scan_timestamp.replace(tzinfo=timezone.utc)
            
            time_diff = datetime.now(timezone.utc) - scan_timestamp
            if time_diff.days > 0:
                relative_time = f"{time_diff.days} day{'s' if time_diff.days > 1 else ''} ago"
            elif time_diff.seconds > 3600:
                hours = time_diff.seconds // 3600
                relative_time = f"{hours} hour{'s' if hours > 1 else ''} ago"
            elif time_diff.seconds > 60:
                minutes = time_diff.seconds // 60
                relative_time = f"{minutes} minute{'s' if minutes > 1 else ''} ago"
            else:
                relative_time = "Just now"
            
            scan_dict['relative_time'] = relative_time
            # Format wallet address for display
            addr = scan.wallet_address
            scan_dict['short_address'] = f"{addr[:8]}...{addr[-6:]}" if len(addr) > 14 else addr
            # Add copy_score as alias for score for history page compatibility
            scan_dict['copy_score'] = scan.score
            # Add created_at as alias for scan_timestamp for history page compatibility
            scan_dict['created_at'] = scan.scan_timestamp.isoformat()
            
            scans_data.append(scan_dict)
        
        return jsonify({
            'success': True,
            'recent_scans': scans_data,
            'scans': scans_data  # Also provide as 'scans' for history page compatibility
        })
        
    except Exception as e:
        log_error(f"Error fetching recent scans: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to fetch recent scans'
        }), 500

@app.route('/get_groups', methods=['GET'])
@login_required
def get_groups():
    """Get user's custom groups"""
    try:
        groups = current_user.get_groups()
        return jsonify({'success': True, 'groups': groups})
    except Exception as e:
        log_error(f"Get groups error: {str(e)}")
        return jsonify({'error': 'Failed to get groups'}), 500

@app.route('/create_group', methods=['POST'])
@login_required
def create_group():
    """Create a new custom group"""
    try:
        data = request.get_json()
        group_name = data.get('name', '').strip()
        group_description = data.get('description', '').strip()
        
        if not group_name:
            return jsonify({'error': 'Group name is required'}), 400
        
        # Get current groups
        groups = current_user.get_groups()
        
        # Check if group already exists
        for group in groups:
            if group.get('name', '').lower() == group_name.lower():
                return jsonify({'error': 'Group already exists'}), 400
        
        # Create new group
        new_group = {
            'name': group_name,
            'description': group_description,
            'created_at': datetime.now(timezone.utc).isoformat(),
            'color': generate_group_color(len(groups))
        }
        
        groups.append(new_group)
        current_user.set_groups(groups)
        db.session.commit()
        
        log_info(f"Group created by {current_user.username}: {group_name}")
        return jsonify({'success': True, 'message': 'Group created successfully!'})
        
    except Exception as e:
        log_error(f"Create group error: {str(e)}")
        return jsonify({'error': 'Failed to create group'}), 500

@app.route('/delete_group', methods=['POST'])
@login_required
def delete_group():
    """Delete a custom group and move wallets to default"""
    try:
        data = request.get_json()
        group_name = data.get('group_name', '').strip()
        
        if not group_name:
            return jsonify({'error': 'Group name is required'}), 400
        
        # Get current groups and watchlist
        groups = current_user.get_groups()
        watchlist = current_user.get_watchlist()
        
        # Remove group from groups list
        groups = [g for g in groups if g.get('name') != group_name]
        current_user.set_groups(groups)
        
        # Move wallets from deleted group to no group
        for wallet in watchlist:
            if wallet.get('group') == group_name:
                wallet['group'] = ''
        
        current_user.watchlist = json.dumps(watchlist)
        db.session.commit()
        
        log_info(f"Group deleted by {current_user.username}: {group_name}")
        return jsonify({'success': True, 'message': 'Group deleted successfully!'})
        
    except Exception as e:
        log_error(f"Delete group error: {str(e)}")
        return jsonify({'error': 'Failed to delete group'}), 500

@app.route('/edit_group', methods=['POST'])
@login_required
def edit_group():
    """Edit a custom group"""
    try:
        data = request.get_json()
        old_name = data.get('old_name', '').strip()
        new_name = data.get('new_name', '').strip()
        new_description = data.get('new_description', '').strip()
        
        if not old_name or not new_name:
            return jsonify({'error': 'Group names are required'}), 400
        
        # Get current groups and watchlist
        groups = current_user.get_groups()
        watchlist = current_user.get_watchlist()
        
        # Find and update the group
        group_found = False
        for group in groups:
            if group.get('name') == old_name:
                group['name'] = new_name
                group['description'] = new_description
                group['updated_at'] = datetime.now(timezone.utc).isoformat()
                group_found = True
                break
        
        if not group_found:
            return jsonify({'error': 'Group not found'}), 404
        
        # Update group references in watchlist
        for wallet in watchlist:
            if wallet.get('group') == old_name:
                wallet['group'] = new_name
        
        current_user.set_groups(groups)
        current_user.watchlist = json.dumps(watchlist)
        db.session.commit()
        
        log_info(f"Group edited by {current_user.username}: {old_name} -> {new_name}")
        return jsonify({'success': True, 'message': 'Group updated successfully!'})
        
    except Exception as e:
        log_error(f"Edit group error: {str(e)}")
        return jsonify({'error': 'Failed to edit group'}), 500

@app.route('/bulk_change_group', methods=['POST'])
@login_required
def bulk_change_group():
    """Change group for multiple wallets"""
    try:
        data = request.get_json()
        wallet_addresses = data.get('wallet_addresses', [])
        new_group = data.get('new_group', '')
        
        if not wallet_addresses:
            return jsonify({'error': 'No wallets selected'}), 400
        
        watchlist = current_user.get_watchlist()
        updated_count = 0
        
        for wallet in watchlist:
            if wallet.get('address') in wallet_addresses:
                wallet['group'] = new_group
                wallet['updated_at'] = datetime.now(timezone.utc).isoformat()
                updated_count += 1
        
        current_user.watchlist = json.dumps(watchlist)
        db.session.commit()
        
        log_info(f"Bulk group change by {current_user.username}: {updated_count} wallets moved to {new_group}")
        return jsonify({'success': True, 'message': f'{updated_count} wallets moved to {new_group}!'})
        
    except Exception as e:
        log_error(f"Bulk change group error: {str(e)}")
        return jsonify({'error': 'Failed to change group'}), 500

@app.route('/bulk_delete_wallets', methods=['POST'])
@login_required
def bulk_delete_wallets():
    """Delete multiple wallets from watchlist"""
    try:
        data = request.get_json()
        wallet_addresses = data.get('wallet_addresses', [])
        
        if not wallet_addresses:
            return jsonify({'error': 'No wallets selected'}), 400
        
        watchlist = current_user.get_watchlist()
        original_count = len(watchlist)
        
        # Remove selected wallets
        watchlist = [w for w in watchlist if w.get('address') not in wallet_addresses]
        deleted_count = original_count - len(watchlist)
        
        current_user.watchlist = json.dumps(watchlist)
        db.session.commit()
        
        log_info(f"Bulk delete by {current_user.username}: {deleted_count} wallets removed")
        return jsonify({'success': True, 'message': f'{deleted_count} wallets removed from watchlist!'})
        
    except Exception as e:
        log_error(f"Bulk delete error: {str(e)}")
        return jsonify({'error': 'Failed to delete wallets'}), 500

@app.route('/get_watchlist_performance', methods=['POST'])
@login_required
def get_watchlist_performance():
    """Get performance data for watchlist wallets using fast analysis"""
    try:
        data = request.get_json()
        period = data.get('period', '7d')
        mode = data.get('mode', 'individual')
        wallets = data.get('wallets', [])
        
        log_info(f"Performance request: period={period}, mode={mode}, wallets_count={len(wallets)}")
        
        # If no wallets provided, get from user's watchlist
        if not wallets:
            watchlist = current_user.get_watchlist()
            if not watchlist:
                log_info("No wallets in watchlist, returning empty data")
                return jsonify({'success': True, 'performance_data': []})
            wallets = watchlist
            log_info(f"Using watchlist data: {len(wallets)} wallets")
        
        log_info(f"Fetching performance data for {len(wallets)} wallets, period: {period}")
        
        # Use asyncio to run fast analysis for all wallets
        async def analyze_all_wallets():
            performance_data = []
            
            # Process wallets with optimized concurrency for speed
            semaphore = asyncio.Semaphore(10)  # Increased from 5 to 10 concurrent analyses
            
            async def analyze_wallet_with_semaphore(wallet_info):
                async with semaphore:
                    wallet_address = wallet_info.get('address')
                    wallet_name = wallet_info.get('name', '')
                    wallet_group = wallet_info.get('group', '')
                    
                    try:
                        # Use fast analysis function with GMGN data
                        result = await analyze_wallet_performance_fast(wallet_address, period, include_gmgn=True)
                        
                        if result['success']:
                            wallet_performance = {
                                'address': wallet_address,
                                'name': wallet_name,
                                'group': wallet_group,
                                'pnl': result['pnl'],
                                'roi': result['roi'],
                                'total_trades': result['total_trades'],
                                'wins': result['wins'],
                                'losses': result['losses'],
                                'win_rate': result['win_rate'],
                                'sol_balance': result.get('sol_balance', 0.0),
                                'tags': result.get('tags', []),
                                'period': period
                            }
                            log_info(f"✓ Fast performance data collected for {wallet_address[:8]}... (PnL: ${result['pnl']:.2f}, ROI: {result['roi']:.1f}%)")
                            return wallet_performance
                        else:
                            # Add empty data for failed analysis
                            log_warn(f"⚠ Fast analysis failed for {wallet_address[:8]}...: {result['error']}")
                            return {
                                'address': wallet_address,
                                'name': wallet_name,
                                'group': wallet_group,
                                'pnl': 0,
                                'roi': 0,
                                'total_trades': 0,
                                'wins': 0,
                                'losses': 0,
                                'win_rate': 0,
                                'sol_balance': 0.0,
                                'tags': [],
                                'period': period,
                                'error': result['error']
                            }
                            
                    except Exception as wallet_error:
                        log_error(f"Error in fast analysis for {wallet_address[:8]}...: {str(wallet_error)}")
                        return {
                            'address': wallet_address,
                            'name': wallet_name,
                            'group': wallet_group,
                            'pnl': 0,
                            'roi': 0,
                            'total_trades': 0,
                            'wins': 0,
                            'losses': 0,
                            'win_rate': 0,
                            'sol_balance': 0.0,
                            'tags': [],
                            'period': period,
                            'error': str(wallet_error)
                        }
            
            # Process all wallets concurrently
            tasks = [analyze_wallet_with_semaphore(wallet) for wallet in wallets]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Filter out exceptions and add to performance_data
            for result in results:
                if not isinstance(result, Exception):
                    performance_data.append(result)
            
            return performance_data
        
        # Run the async analysis
        import asyncio
        performance_data = asyncio.run(analyze_all_wallets())
        
        log_info(f"Fast performance data collection completed: {len(performance_data)} wallets processed")
        
        # If group mode, aggregate data by groups
        if mode == 'group':
            group_data = {}
            
            for wallet in performance_data:
                group_name = wallet['group'] or 'Ungrouped'
                
                if group_name not in group_data:
                    group_data[group_name] = {
                        'name': group_name,
                        'wallet_count': 0,
                        'total_pnl': 0,
                        'total_trades': 0,
                        'total_wins': 0,
                        'total_losses': 0,
                        'wallets': []
                    }
                
                group_data[group_name]['wallet_count'] += 1
                group_data[group_name]['total_pnl'] += wallet['pnl']
                group_data[group_name]['total_trades'] += wallet['total_trades']
                group_data[group_name]['total_wins'] += wallet['wins']
                group_data[group_name]['total_losses'] += wallet['losses']
                group_data[group_name]['wallets'].append(wallet)
            
            # Calculate aggregated metrics for each group
            aggregated_data = []
            for group_name, group_info in group_data.items():
                total_analyzed_trades = group_info['total_wins'] + group_info['total_losses']
                win_rate = (group_info['total_wins'] / total_analyzed_trades * 100) if total_analyzed_trades > 0 else 0
                
                # Calculate average ROI from individual wallet ROIs
                total_roi = sum(wallet['roi'] for wallet in group_info['wallets'])
                avg_roi = total_roi / group_info['wallet_count'] if group_info['wallet_count'] > 0 else 0
                
                # Find best performer in group
                best_performer = 'N/A'
                best_pnl = float('-inf')
                for wallet in group_info['wallets']:
                    if wallet['pnl'] > best_pnl:
                        best_pnl = wallet['pnl']
                        best_performer = wallet['name'] or wallet['address'][:8] + '...'
                
                aggregated_data.append({
                    'name': group_name,
                    'wallet_count': group_info['wallet_count'],
                    'total_pnl': group_info['total_pnl'],
                    'total_trades': group_info['total_trades'],
                    'win_rate': win_rate,
                    'avg_roi': avg_roi,
                    'best_performer': best_performer
                })
            
            # Sort by total PnL descending
            aggregated_data.sort(key=lambda x: x['total_pnl'], reverse=True)
            performance_data = aggregated_data
        
        return jsonify({
            'success': True,
            'performance_data': performance_data,
            'period': period,
            'mode': mode,
            'total_wallets': len(wallets),
            'processed_wallets': len(performance_data)
        })
        
    except Exception as e:
        log_error(f"Get watchlist performance error: {str(e)}")
        return jsonify({'error': 'Failed to get performance data'}), 500

@app.route('/download/<filename>')
@login_required
def download_file(filename):
    """Download Excel file - requires authentication and auto-deletes after download"""
    try:
        # Security check: ensure filename contains current user's username
        expected_prefix = f"whad_analysis_{current_user.username}_"
        if not filename.startswith(expected_prefix):
            return jsonify({'error': 'Access denied'}), 403
        
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        if os.path.exists(file_path):
            # Schedule immediate deletion after download
            delete_file_immediately(file_path)
            log_info(f"📥 User {current_user.username} downloading: {filename}")
            return send_file(file_path, as_attachment=True)
        else:
            return jsonify({'error': 'File not found'}), 404
    except Exception as e:
        log_error(f"Download error for {filename}: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/health')
def health_check():
    """Health check endpoint for monitoring"""
    try:
        # Basic health check - just return success
        status = {
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'version': '2.0.0',
            'admin_enabled': not globals().get('ADMIN_DISABLED', False)
        }
        return jsonify(status), 200
    except Exception as e:
        log_error(f"Health check failed: {e}")
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }), 503

@app.route('/admin/cleanup_legacy_users', methods=['POST'])
def cleanup_legacy_admin_users():
    """Special endpoint to cleanup old hardcoded admin users - accessible without auth for deployment fixes"""
    try:
        if globals().get('ADMIN_DISABLED', False):
            return jsonify({'error': 'Admin functionality disabled - ADMIN_PASSWORD not set'}), 503
        
        # Check if the request includes the current admin password as verification
        data = request.get_json() or {}
        provided_password = data.get('admin_password')
        
        if not provided_password or provided_password != ADMIN_PASSWORD:
            return jsonify({'error': 'Admin password required for cleanup'}), 401
        
        cleanup_results = []
        
        # Remove old hardcoded admin users
        old_hardcoded_users = ["whadgod"]  # Specific old hardcoded usernames to remove
        for old_username in old_hardcoded_users:
            if old_username != ADMIN_USERNAME:
                old_user = User.query.filter_by(username=old_username).first()
                if old_user:
                    log_info(f"🧹 Cleanup: Removing old hardcoded admin user: {old_username}")
                    db.session.delete(old_user)
                    cleanup_results.append(f"Removed old admin user: {old_username}")
        
        # Ensure current admin user exists and is properly configured
        admin_user = User.query.filter_by(username=ADMIN_USERNAME).first()
        if not admin_user:
            admin_user = User(username=ADMIN_USERNAME, is_admin=True, is_active=True)
            admin_user.set_password(ADMIN_PASSWORD)
            db.session.add(admin_user)
            cleanup_results.append(f"Created new admin user: {ADMIN_USERNAME}")
        else:
            admin_user.set_password(ADMIN_PASSWORD)
            admin_user.is_admin = True
            admin_user.is_active = True
            cleanup_results.append(f"Updated admin user: {ADMIN_USERNAME}")
        
        db.session.commit()
        
        log_info(f"Admin cleanup completed: {cleanup_results}")
        
        return jsonify({
            'success': True,
            'message': 'Legacy admin users cleaned up successfully',
            'actions_taken': cleanup_results,
            'current_admin': ADMIN_USERNAME,
            'timestamp': datetime.now().isoformat()
        }), 200
        
    except Exception as e:
        log_error(f"Admin cleanup failed: {e}")
        return jsonify({
            'success': False,
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }), 500

# Time period mapping and filtering functions
def map_time_period_to_legacy(time_period: str) -> str:
    """Map frontend time periods to legacy WHAD analysis periods"""
    period_mapping = {
        '6h': '7d',    # Use 7d data and filter to 6h
        '1d': '7d',    # Use 7d data and filter to 1d
        '7d': '7d',    # Direct mapping
        '14d': '14d',  # Direct mapping
        '30d': '30d',  # Direct mapping
        'max': 'maxx'  # Direct mapping
    }
    return period_mapping.get(time_period, '7d')

def filter_data_by_time_period(raw_data: list, target_period: str) -> list:
    """Filter raw wallet data to match the target time period"""
    if target_period in ['7d', '14d', '30d']:
        # No filtering needed for these periods
        return raw_data
    
    # Calculate cutoff timestamp (Unix timestamp)
    current_time = int(time.time())
    if target_period == '6h':
        cutoff_timestamp = current_time - (6 * 60 * 60)  # 6 hours in seconds
    elif target_period == '1d':
        cutoff_timestamp = current_time - (24 * 60 * 60)  # 1 day in seconds
    else:
        # Default to no filtering
        return raw_data
    
    log_info(f"Filtering data for {target_period}: cutoff_timestamp={cutoff_timestamp}, current_time={current_time}")
    
    # Filter transactions by timestamp
    filtered_data = []
    for entry in raw_data:
        try:
            # Check various timestamp fields that might exist
            entry_timestamp = (
                entry.get('last_active_timestamp') or 
                entry.get('blockTime') or 
                entry.get('timestamp') or 
                entry.get('end_holding_at') or
                0
            )
            
            # Convert to int if it's a float or string
            if isinstance(entry_timestamp, (str, float)):
                entry_timestamp = int(float(entry_timestamp))
            
            # Include entry if timestamp is within the target period
            if entry_timestamp >= cutoff_timestamp:
                filtered_data.append(entry)
                
        except Exception as e:
            # If timestamp parsing fails, include the transaction to be safe
            log_warn(f"Failed to parse timestamp for entry: {e}")
            filtered_data.append(entry)
    
    log_info(f"Filtered {len(raw_data)} entries to {len(filtered_data)} for period {target_period}")
    return filtered_data

# Fast performance analysis function
async def analyze_wallet_performance_fast(wallet_address: str, time_period: str, include_gmgn: bool = True) -> dict:
    """Optimized fast wallet analysis for web interface with caching and reduced timeouts"""
    start_time = time.time()
    
    try:
        # Check cache first
        cached_result = wallet_cache.get(wallet_address, time_period)
        if cached_result:
            cached_result['from_cache'] = True
            return cached_result
        
        # Step 1: Map time period and fetch wallet data with aggressive timeout
        legacy_period = map_time_period_to_legacy(time_period)
        log_info(f"Analyzing {wallet_address[:8]}... for period {time_period} (using legacy period: {legacy_period})")
        
        try:
            # Use optimized paginator with faster settings
            paginator = WalletPaginator(
                wallet_address, 
                time_period=legacy_period, 
                verbose=False,
                delay_between_pages=0.2  # Even faster for performance mode
            )
            raw_wallet_data = await asyncio.wait_for(
                run_blocking(paginator.fetch_all),
                timeout=300.0  # Increased to 5 minutes to prevent timeouts
            )
        except asyncio.TimeoutError:
            return {
                'success': False,
                'error': 'Data fetching timeout (5min limit)',
                'analysis_time': time.time() - start_time
            }
        
        if not raw_wallet_data:
            return {
                'success': False,
                'error': 'No trading data found',
                'analysis_time': time.time() - start_time
            }

        # Step 1.5: Filter data by target time period if needed
        if time_period in ['6h', '1d']:
            log_info(f"Before filtering: {len(raw_wallet_data)} entries for {time_period}")
            # Debug: Show sample entry structure
            if raw_wallet_data:
                sample_entry = raw_wallet_data[0]
                log_info(f"Sample entry keys: {list(sample_entry.keys())}")
                log_info(f"Sample timestamps: last_active_timestamp={sample_entry.get('last_active_timestamp')}, blockTime={sample_entry.get('blockTime')}")
            
            # Store original data for fallback
            original_data = raw_wallet_data.copy()
            raw_wallet_data = filter_data_by_time_period(raw_wallet_data, time_period)
            log_info(f"After filtering: {len(raw_wallet_data)} entries for {time_period}")
            
            if not raw_wallet_data:
                # Fallback: If no recent activity, try with a slightly longer period
                log_warn(f"No activity found in {time_period}, trying fallback approach")
                
                # For very short periods, if no recent activity, use all available data but note the limitation
                if time_period == '6h':
                    # Try 1 day as fallback
                    fallback_cutoff = int(time.time()) - (24 * 60 * 60)
                    raw_wallet_data = [entry for entry in original_data if 
                                     (entry.get('last_active_timestamp') or 0) >= fallback_cutoff]
                    log_info(f"Fallback filtering (1d): {len(raw_wallet_data)} entries")
                
                if not raw_wallet_data:
                    return {
                        'success': False,
                        'error': f'No trading activity in the last {time_period}',
                        'analysis_time': time.time() - start_time
                    }

        # Step 2: Calculate basic metrics only (no TP calculations)
        metrics = calculate_metrics(raw_wallet_data)
        if (metrics.get('total_token_positions', 0) == 0 and 
            metrics.get('num_open_positions_with_cost', 0) == 0):
            return {
                'success': False,
                'error': 'No significant trading activity',
                'analysis_time': time.time() - start_time
            }
        
        # Step 3: Format results and calculate score (no TP calculations)
        summary_dict = format_results_as_dict(metrics, wallet_address, time_period)
        score_info = calculate_wallet_score_and_labels(summary_dict, time_period)
        summary_dict.update(score_info)
        
        # Debug logging - show key fields
        log_info(f"Debug - Summary dict keys for {wallet_address[:8]}...: {list(summary_dict.keys())}")
        log_info(f"Debug - Key values: total_tokens_traded={summary_dict.get('total_tokens_traded')}, winning_trades={summary_dict.get('winning_trades')}, losing_trades={summary_dict.get('losing_trades')}")
        
        # Skip inactive or holder-only wallets
        profile_label = summary_dict.get('profile_label', '')
        total_trades_check = summary_dict.get('total_tokens_traded', 0)
        
        if (profile_label == WalletClassification.INACTIVE.value or
            (profile_label == WalletClassification.PORTFOLIO_HOLDER.value and total_trades_check == 0)):
            return {
                'success': False,
                'error': 'Inactive wallet or portfolio holder only',
                'analysis_time': time.time() - start_time
            }

        analysis_time = time.time() - start_time
        
        # Extract key performance metrics for dashboard
        total_trades = int(summary_dict.get('total_tokens_traded', 0))
        wins = int(summary_dict.get('winning_trades', 0))
        losses = int(summary_dict.get('losing_trades', 0))
        
        # Debug logging
        log_info(f"Debug - Wallet {wallet_address[:8]}... metrics: trades={total_trades}, wins={wins}, losses={losses}")
        
        performance_data = {
            'success': True,
            'address': wallet_address,
            'pnl': float(summary_dict.get('net_pnl_sum_components_usd', 0)),
            'roi': float(summary_dict.get('overall_roi', 0)),
            'total_trades': total_trades,
            'wins': wins,
            'losses': losses,
            'win_rate': float(summary_dict.get('winrate', 0)),
            'score': summary_dict.get('copyability_score', 0),
            'analysis_time': analysis_time,
            'period': time_period,
            'from_cache': False
        }
        
        # Fetch GMGN data if requested
        if include_gmgn:
            try:
                gmgn_data = await fetch_wallet_gmgn_data(wallet_address, legacy_period)
                if gmgn_data and gmgn_data.get('success'):
                    performance_data['sol_balance'] = gmgn_data.get('sol_balance', 0.0)
                    performance_data['tags'] = gmgn_data.get('tags', [])
                    performance_data['gmgn_data'] = gmgn_data
                    log_info(f"✓ Added GMGN data to fast analysis: SOL {gmgn_data.get('sol_balance', 0):.4f}, Tags: {gmgn_data.get('tags', [])}")
                else:
                    performance_data['sol_balance'] = 0.0
                    performance_data['tags'] = []
            except Exception as gmgn_error:
                log_warn(f"GMGN fetch failed in fast analysis for {wallet_address[:8]}...: {gmgn_error}")
                performance_data['sol_balance'] = 0.0
                performance_data['tags'] = []
        
        # Cache the successful result
        wallet_cache.set(wallet_address, time_period, performance_data)
        
        return performance_data
        
    except Exception as e:
        return {
            'success': False,
            'error': f'Analysis failed: {str(e)}',
            'analysis_time': time.time() - start_time
        }

# ============================================================================
# ADMIN PANEL ROUTES - GOD MODE
# ============================================================================

@app.route('/admin')
@app.route('/admin/')
@admin_required
def admin_dashboard():
    """Admin dashboard - GOD mode overview"""
    try:
        # Get system statistics
        total_users = User.query.count()
        active_users = User.query.filter_by(is_active=True).count()
        admin_users = User.query.filter_by(is_admin=True).count()
        
        # Get recent users (last 10)
        recent_users = User.query.order_by(User.created_at.desc()).limit(10).all()
        
        # Get users with recent activity
        recent_logins = User.query.filter(User.last_login.isnot(None)).order_by(User.last_login.desc()).limit(10).all()
        
        # Get recent scan history for display
        try:
            recent_scans_list = WalletScanHistory.query.order_by(WalletScanHistory.scan_timestamp.desc()).limit(10).all()
        except Exception as e:
            log_warn(f"Failed to get recent scans: {e}")
            recent_scans_list = []
        
        # Calculate total watchlist entries across all users
        total_watchlist_entries = 0
        total_groups = 0
        total_proxies = 0
        
        for user in User.query.all():
            watchlist = user.get_watchlist()
            groups = user.get_groups()
            proxies = user.get_proxies()
            total_watchlist_entries += len(watchlist)
            total_groups += len(groups)
            total_proxies += len(proxies)
        
        # Get scan history statistics
        try:
            total_scans = WalletScanHistory.query.count()
            successful_scans = WalletScanHistory.query.filter_by(analysis_success=True).count()
            unique_scanned_wallets = db.session.query(WalletScanHistory.wallet_address).distinct().count()
            recent_scans_count = WalletScanHistory.query.filter(
                WalletScanHistory.scan_timestamp >= datetime.now(timezone.utc) - timedelta(days=7)
            ).count()
        except Exception as e:
            log_warn(f"Failed to get scan history statistics: {e}")
            total_scans = 0
            successful_scans = 0
            unique_scanned_wallets = 0
            recent_scans_count = 0
        
        stats = {
            'total_users': total_users,
            'active_users': active_users,
            'inactive_users': total_users - active_users,
            'admin_users': admin_users,
            'total_watchlist_entries': total_watchlist_entries,
            'total_groups': total_groups,
            'total_proxies': total_proxies,
            'total_scans': total_scans,
            'successful_scans': successful_scans,
            'unique_scanned_wallets': unique_scanned_wallets,
            'recent_scans': recent_scans_count
        }
        
        return render_template('admin/dashboard.html', 
                             stats=stats, 
                             recent_users=recent_users,
                             recent_logins=recent_logins,
                             recent_scans=recent_scans_list)
        
    except Exception as e:
        log_error(f"Admin dashboard error: {str(e)}")
        flash('Error loading admin dashboard', 'error')
        return redirect(url_for('index'))

@app.route('/admin/users')
@admin_required
def admin_users():
    """Admin user management page"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = 20
        
        # Get users with pagination
        users = User.query.order_by(User.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        # Get user statistics for each user
        user_stats = {}
        for user in users.items:
            user_stats[user.id] = user.get_stats()
        
        return render_template('admin/users.html', 
                             users=users, 
                             user_stats=user_stats)
        
    except Exception as e:
        log_error(f"Admin users page error: {str(e)}")
        flash('Error loading users page', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/user/<int:user_id>')
@admin_required
def admin_user_detail(user_id):
    """Admin user detail page - view/edit specific user"""
    try:
        user = User.query.get_or_404(user_id)
        
        # Get user's complete data
        watchlist = user.get_watchlist()
        groups = user.get_groups()
        proxies = user.get_proxies()
        stats = user.get_stats()
        
        # Get user's scan history (latest 20 scans with pagination support)
        page = request.args.get('scan_page', 1, type=int)
        scan_history = WalletScanHistory.query.filter_by(user_id=user_id)\
            .order_by(WalletScanHistory.scan_timestamp.desc())\
            .paginate(page=page, per_page=10, error_out=False)
        
        # Calculate scan statistics
        total_scans = WalletScanHistory.query.filter_by(user_id=user_id).count()
        successful_scans = WalletScanHistory.query.filter_by(user_id=user_id, analysis_success=True).count()
        failed_scans = total_scans - successful_scans
        
        scan_stats = {
            'total_scans': total_scans,
            'successful_scans': successful_scans,
            'failed_scans': failed_scans,
            'success_rate': (successful_scans / total_scans * 100) if total_scans > 0 else 0
        }
        
        return render_template('admin/user_detail.html',
                             user=user,
                             watchlist=watchlist,
                             groups=groups,
                             proxies=proxies,
                             stats=stats,
                             scan_history=scan_history,
                             scan_stats=scan_stats)
        
    except Exception as e:
        log_error(f"Admin user detail error: {str(e)}")
        flash('Error loading user details', 'error')
        return redirect(url_for('admin_users'))

@app.route('/admin/user/<int:user_id>/toggle_status', methods=['POST'])
@admin_required
def admin_toggle_user_status(user_id):
    """Toggle user active/inactive status"""
    try:
        user = User.query.get_or_404(user_id)
        
        if user.is_active:
            user.deactivate()
            action = 'deactivated'
        else:
            user.activate()
            action = 'activated'
        
        log_info(f"Admin {current_user.username} {action} user {user.username}")
        return jsonify({'success': True, 'message': f'User {action} successfully', 'new_status': user.is_active})
        
    except Exception as e:
        log_error(f"Admin toggle user status error: {str(e)}")
        return jsonify({'error': 'Failed to toggle user status'}), 500

@app.route('/admin/user/<int:user_id>/toggle_admin', methods=['POST'])
@admin_required
def admin_toggle_admin_status(user_id):
    """Toggle user admin status"""
    try:
        user = User.query.get_or_404(user_id)
        
        # Prevent removing admin from the main admin account
        if user.username == ADMIN_USERNAME:
            return jsonify({'error': 'Cannot modify main admin account'}), 400
        
        if user.is_admin:
            user.remove_admin()
            action = 'removed admin privileges from'
        else:
            user.make_admin()
            action = 'granted admin privileges to'
        
        log_info(f"Admin {current_user.username} {action} user {user.username}")
        return jsonify({'success': True, 'message': f'Admin status updated successfully', 'new_status': user.is_admin})
        
    except Exception as e:
        log_error(f"Admin toggle admin status error: {str(e)}")
        return jsonify({'error': 'Failed to toggle admin status'}), 500

@app.route('/admin/user/<int:user_id>/toggle_team', methods=['POST'])
@admin_required
def admin_toggle_team_status(user_id):
    """Toggle user team member status"""
    try:
        user = User.query.get_or_404(user_id)
        
        if user.is_team:
            user.remove_team()
            action = 'removed team privileges from'
        else:
            user.make_team()
            action = 'granted team privileges to'
        
        log_info(f"Admin {current_user.username} {action} user {user.username}")
        return jsonify({'success': True, 'message': f'Team status updated successfully', 'new_status': user.is_team})
        
    except Exception as e:
        log_error(f"Admin toggle team status error: {str(e)}")
        return jsonify({'error': 'Failed to toggle team status'}), 500

@app.route('/admin/user/<int:user_id>/delete', methods=['POST'])
@admin_required
def admin_delete_user(user_id):
    """Delete user account"""
    try:
        user = User.query.get_or_404(user_id)
        
        # Prevent deleting the main admin account
        if user.username == ADMIN_USERNAME:
            return jsonify({'error': 'Cannot delete main admin account'}), 400
        
        username = user.username
        db.session.delete(user)
        db.session.commit()
        
        log_info(f"Admin {current_user.username} deleted user {username}")
        return jsonify({'success': True, 'message': f'User {username} deleted successfully'})
        
    except Exception as e:
        log_error(f"Admin delete user error: {str(e)}")
        return jsonify({'error': 'Failed to delete user'}), 500

@app.route('/admin/user/<int:user_id>/clear_data', methods=['POST'])
@admin_required
def admin_clear_user_data(user_id):
    """Clear user's watchlist, groups, and proxies"""
    try:
        user = User.query.get_or_404(user_id)
        data_type = request.get_json().get('data_type', 'all')
        
        if data_type == 'watchlist' or data_type == 'all':
            user.watchlist = None
        if data_type == 'groups' or data_type == 'all':
            user.wallet_groups = None
        if data_type == 'proxies' or data_type == 'all':
            user.proxies = None
        
        db.session.commit()
        
        log_info(f"Admin {current_user.username} cleared {data_type} data for user {user.username}")
        return jsonify({'success': True, 'message': f'User {data_type} data cleared successfully'})
        
    except Exception as e:
        log_error(f"Admin clear user data error: {str(e)}")
        return jsonify({'error': 'Failed to clear user data'}), 500

@app.route('/admin/users/<int:user_id>/toggle_dbot_access', methods=['POST'])
@admin_required
def toggle_dbot_access(user_id):
    """Grant or revoke DBot access for a specific user"""
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Toggle DBot access
        if hasattr(user, 'has_dbot_access') and user.has_dbot_access:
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

@app.route('/admin/user/<int:user_id>/edit_watchlist', methods=['POST'])
@admin_required
def admin_edit_user_watchlist(user_id):
    """Edit user's watchlist"""
    try:
        user = User.query.get_or_404(user_id)
        data = request.get_json()
        action = data.get('action')
        
        if action == 'add':
            wallet_address = data.get('wallet_address', '').strip()
            wallet_name = data.get('wallet_name', '').strip()
            wallet_group = data.get('wallet_group', 'default')
            
            if not wallet_address:
                return jsonify({'error': 'Wallet address is required'}), 400
            
            user.add_to_watchlist(wallet_address, wallet_name, wallet_group)
            log_info(f"Admin {current_user.username} added wallet to {user.username}'s watchlist: {wallet_address[:8]}...")
            return jsonify({'success': True, 'message': 'Wallet added to user watchlist'})
            
        elif action == 'remove':
            wallet_address = data.get('wallet_address', '').strip()
            watchlist = user.get_watchlist()
            watchlist = [w for w in watchlist if w.get('address') != wallet_address]
            user.watchlist = json.dumps(watchlist)
            db.session.commit()
            
            log_info(f"Admin {current_user.username} removed wallet from {user.username}'s watchlist: {wallet_address[:8]}...")
            return jsonify({'success': True, 'message': 'Wallet removed from user watchlist'})
        
        return jsonify({'error': 'Invalid action'}), 400
        
    except Exception as e:
        log_error(f"Admin edit user watchlist error: {str(e)}")
        return jsonify({'error': 'Failed to edit user watchlist'}), 500

@app.route('/admin/system_stats')
@admin_required
def admin_system_stats():
    """Get system statistics for admin dashboard"""
    try:
        # Database statistics
        total_users = User.query.count()
        active_users = User.query.filter_by(is_active=True).count()
        admin_users = User.query.filter_by(is_admin=True).count()
        team_users = User.query.filter(
            (User.is_team == True) | (User.is_admin == True)
        ).count()
        
        # Recent activity
        recent_registrations = User.query.filter(
            User.created_at >= datetime.now(timezone.utc) - timedelta(days=7)
        ).count()
        
        recent_logins = User.query.filter(
            User.last_login >= datetime.now(timezone.utc) - timedelta(days=7)
        ).count() if User.query.filter(User.last_login.isnot(None)).count() > 0 else 0
        
        # File system statistics
        import os
        temp_files = len([f for f in os.listdir(UPLOAD_FOLDER) if f.endswith('.xlsx')])
        
        stats = {
            'database': {
                'total_users': total_users,
                'active_users': active_users,
                'inactive_users': total_users - active_users,
                'admin_users': admin_users,
                'team_users': team_users,
                'recent_registrations': recent_registrations,
                'recent_logins': recent_logins
            },
            'files': {
                'temp_excel_files': temp_files
            }
        }
        
        return jsonify({'success': True, 'stats': stats})
        
    except Exception as e:
        log_error(f"Admin system stats error: {str(e)}")
        return jsonify({'error': 'Failed to get system statistics'}), 500

@app.route('/admin/dbot/overview', methods=['GET'])
@admin_required
def admin_dbot_overview():
    """Get overview of DBot usage and users"""
    try:
        # Get users with DBot access
        dbot_users = User.query.filter_by(has_dbot_access=True).all()
        
        # For now, just return basic info without DBot task data
        # TODO: Implement proper DBot task tracking with SQLAlchemy models
        active_tasks = 0
        tasks_by_user = []
        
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
                'dbot_wallet_id': user.dbot_wallet_id or 'Not set',
                'dbot_api_key_set': bool(user.dbot_api_key)
            }
            overview['users'].append(user_info)
        
        return jsonify(overview)
        
    except Exception as e:
        log_error(f"Error getting DBot overview: {e}")
        return jsonify({'error': 'Failed to get DBot overview'}), 500

@app.route('/admin/team_members')
@admin_required
def admin_team_members():
    """Get all team members and their webhook status"""
    try:
        team_members = User.query.filter(
            ((User.is_team == True) | (User.is_admin == True)) & (User.is_active == True)
        ).all()
        
        team_data = []
        for user in team_members:
            team_data.append({
                'id': user.id,
                'username': user.username,
                'created_at': user.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                'last_login': user.last_login.strftime('%Y-%m-%d %H:%M:%S') if user.last_login else 'Never',
                'has_webhook': bool(user.discord_webhook_url),
                'webhook_url': user.discord_webhook_url[:50] + '...' if user.discord_webhook_url else None,  # Truncated for security
                'stats': user.get_stats()
            })
        
        return jsonify({'success': True, 'team_members': team_data, 'total_count': len(team_data)})
        
    except Exception as e:
        log_error(f"Admin team members error: {str(e)}")
        return jsonify({'error': 'Failed to get team members'}), 500

@app.route('/admin/cleanup_files', methods=['POST'])
@admin_required
def admin_cleanup_files():
    """Clean up old temporary files"""
    try:
        import os
        import time
        
        cleaned_count = 0
        cutoff_time = time.time() - (24 * 60 * 60)  # 24 hours ago
        
        for filename in os.listdir(UPLOAD_FOLDER):
            if filename.endswith('.xlsx'):
                file_path = os.path.join(UPLOAD_FOLDER, filename)
                if os.path.getmtime(file_path) < cutoff_time:
                    try:
                        os.remove(file_path)
                        cleaned_count += 1
                    except Exception as e:
                        log_warn(f"Failed to delete file {filename}: {e}")
        
        log_info(f"Admin {current_user.username} cleaned up {cleaned_count} old files")
        return jsonify({'success': True, 'message': f'Cleaned up {cleaned_count} old files'})
        
    except Exception as e:
        log_error(f"Admin cleanup files error: {str(e)}")
        return jsonify({'error': 'Failed to cleanup files'}), 500

@app.route('/admin/scan_history')
@admin_required
def admin_scan_history():
    """Admin scan history page"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = 50
        user_filter = request.args.get('user', '')
        
        # Build query
        query = WalletScanHistory.query
        
        if user_filter:
            query = query.filter(WalletScanHistory.username.contains(user_filter))
        
        # Get scan history with pagination
        scans = query.order_by(WalletScanHistory.scan_timestamp.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        # Get summary statistics
        total_scans = WalletScanHistory.query.count()
        successful_scans = WalletScanHistory.query.filter_by(analysis_success=True).count()
        failed_scans = total_scans - successful_scans
        unique_wallets = db.session.query(WalletScanHistory.wallet_address).distinct().count()
        unique_users = db.session.query(WalletScanHistory.username).distinct().count()
        
        stats = {
            'total_scans': total_scans,
            'successful_scans': successful_scans,
            'failed_scans': failed_scans,
            'unique_wallets': unique_wallets,
            'unique_users': unique_users,
            'success_rate': (successful_scans / total_scans * 100) if total_scans > 0 else 0
        }
        
        return render_template('admin/scan_history.html', 
                             scans=scans, 
                             stats=stats,
                             user_filter=user_filter)
        
    except Exception as e:
        log_error(f"Admin scan history error: {str(e)}")
        flash('Error loading scan history', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/export_scan_history')
@admin_required
def admin_export_scan_history():
    """Export scan history to Excel"""
    try:
        import pandas as pd
        from io import BytesIO
        
        user_filter = request.args.get('user', '')
        export_type = request.args.get('type', 'all')  # all, successful, failed
        
        # Build query
        query = WalletScanHistory.query
        
        if user_filter:
            query = query.filter(WalletScanHistory.username.contains(user_filter))
        
        if export_type == 'successful':
            query = query.filter_by(analysis_success=True)
        elif export_type == 'failed':
            query = query.filter_by(analysis_success=False)
        
        # Get data
        scans = query.order_by(WalletScanHistory.scan_timestamp.desc()).all()
        
        if not scans:
            return jsonify({'error': 'No scan history found'}), 404
        
        # Convert to DataFrame
        data = []
        for scan in scans:
            data.append({
                'ID': scan.id,
                'Wallet Address': scan.wallet_address,
                'Username': scan.username,
                'Time Period': scan.time_period,
                'Scan Date': scan.scan_timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                'Success': 'Yes' if scan.analysis_success else 'No',
                'PnL (USD)': scan.pnl if scan.analysis_success else 'N/A',
                'ROI (%)': scan.roi if scan.analysis_success else 'N/A',
                'Total Trades': scan.total_trades if scan.analysis_success else 'N/A',
                'Wins': scan.wins if scan.analysis_success else 'N/A',
                'Losses': scan.losses if scan.analysis_success else 'N/A',
                'Win Rate (%)': scan.win_rate if scan.analysis_success else 'N/A',
                'Score': scan.score if scan.analysis_success else 'N/A',
                'Error Message': scan.error_message if not scan.analysis_success else '',
                'Excel File': scan.excel_filename or ''
            })
        
        df = pd.DataFrame(data)
        
        # Create Excel file
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Scan History', index=False)
            
            # Add summary sheet
            summary_data = {
                'Metric': ['Total Scans', 'Successful Scans', 'Failed Scans', 'Unique Wallets', 'Unique Users', 'Success Rate (%)'],
                'Value': [
                    len(scans),
                    len([s for s in scans if s.analysis_success]),
                    len([s for s in scans if not s.analysis_success]),
                    len(set(s.wallet_address for s in scans)),
                    len(set(s.username for s in scans)),
                    round(len([s for s in scans if s.analysis_success]) / len(scans) * 100, 2) if scans else 0
                ]
            }
            summary_df = pd.DataFrame(summary_data)
            summary_df.to_excel(writer, sheet_name='Summary', index=False)
        
        output.seek(0)
        
        # Generate filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"whad_scan_history_{export_type}_{timestamp}.xlsx"
        
        log_info(f"Admin {current_user.username} exported scan history: {len(scans)} records")
        
        return send_file(
            BytesIO(output.read()),
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        log_error(f"Admin export scan history error: {str(e)}")
        return jsonify({'error': 'Failed to export scan history'}), 500

@app.route('/admin/export_watchlists')
@admin_required
def admin_export_watchlists():
    """Export all user watchlists to Excel"""
    try:
        import pandas as pd
        from io import BytesIO
        
        user_filter = request.args.get('user', '')
        
        # Get all users
        query = User.query
        if user_filter:
            query = query.filter(User.username.contains(user_filter))
        
        users = query.all()
        
        if not users:
            return jsonify({'error': 'No users found'}), 404
        
        # Collect all watchlist data
        all_watchlist_data = []
        user_summary_data = []
        
        for user in users:
            watchlist = user.get_watchlist()
            groups = user.get_groups()
            
            # Create group name mapping
            group_names = {g.get('name', 'default'): g.get('description', '') for g in groups}
            
            user_summary_data.append({
                'Username': user.username,
                'User ID': user.id,
                'Total Wallets': len(watchlist),
                'Total Groups': len(groups),
                'Account Created': user.created_at.strftime('%Y-%m-%d'),
                'Last Login': user.last_login.strftime('%Y-%m-%d %H:%M') if user.last_login else 'Never',
                'Status': 'Active' if user.is_active else 'Inactive',
                'Admin': 'Yes' if user.is_admin else 'No'
            })
            
            for wallet in watchlist:
                all_watchlist_data.append({
                    'Username': user.username,
                    'User ID': user.id,
                    'Wallet Address': wallet.get('address', ''),
                    'Wallet Name': wallet.get('name', ''),
                    'Group': wallet.get('group', 'default'),
                    'Group Description': group_names.get(wallet.get('group', 'default'), ''),
                    'Added Date': wallet.get('added_at', '')[:10] if wallet.get('added_at') else '',
                    'Last Analyzed': wallet.get('last_analyzed', ''),
                    'Analysis Count': wallet.get('analysis_count', 0)
                })
        
        if not all_watchlist_data:
            return jsonify({'error': 'No watchlist data found'}), 404
        
        # Create DataFrames
        watchlist_df = pd.DataFrame(all_watchlist_data)
        summary_df = pd.DataFrame(user_summary_data)
        
        # Create Excel file
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            watchlist_df.to_excel(writer, sheet_name='All Watchlists', index=False)
            summary_df.to_excel(writer, sheet_name='User Summary', index=False)
            
            # Add overall statistics
            overall_stats = {
                'Metric': [
                    'Total Users', 'Active Users', 'Admin Users', 
                    'Total Wallets', 'Unique Wallets', 'Total Groups'
                ],
                'Value': [
                    len(users),
                    len([u for u in users if u.is_active]),
                    len([u for u in users if u.is_admin]),
                    len(all_watchlist_data),
                    len(set(w['Wallet Address'] for w in all_watchlist_data)),
                    sum(len(u.get_groups()) for u in users)
                ]
            }
            stats_df = pd.DataFrame(overall_stats)
            stats_df.to_excel(writer, sheet_name='Overall Stats', index=False)
        
        output.seek(0)
        
        # Generate filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"whad_watchlists_export_{timestamp}.xlsx"
        
        log_info(f"Admin {current_user.username} exported watchlists: {len(all_watchlist_data)} wallets from {len(users)} users")
        
        return send_file(
            BytesIO(output.read()),
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        log_error(f"Admin export watchlists error: {str(e)}")
        return jsonify({'error': 'Failed to export watchlists'}), 500

# Database initialization moved to consolidated section below

# Simple memory cache for wallet analysis results
class WalletAnalysisCache:
    def __init__(self, max_size=1000, ttl_minutes=15):
        self.cache = OrderedDict()
        self.max_size = max_size
        self.ttl_seconds = ttl_minutes * 60
        
    def _generate_key(self, wallet_address: str, time_period: str) -> str:
        """Generate cache key"""
        key_data = f"{wallet_address}_{time_period}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def get(self, wallet_address: str, time_period: str) -> Optional[Dict]:
        """Get cached result if not expired"""
        cache_key = self._generate_key(wallet_address, time_period)
        
        if cache_key in self.cache:
            cached_data, timestamp = self.cache[cache_key]
            if time.time() - timestamp < self.ttl_seconds:
                # Move to end (LRU)
                self.cache.move_to_end(cache_key)
                log_info(f"Cache hit for {wallet_address[:8]}...")
                return cached_data
            else:
                # Expired, remove it
                del self.cache[cache_key]
        
        return None
    
    def set(self, wallet_address: str, time_period: str, result: Dict):
        """Cache analysis result"""
        cache_key = self._generate_key(wallet_address, time_period)
        
        # Remove oldest if at capacity
        if len(self.cache) >= self.max_size:
            self.cache.popitem(last=False)
        
        self.cache[cache_key] = (result, time.time())

# Initialize cache
wallet_cache = WalletAnalysisCache(max_size=500, ttl_minutes=10)

def create_performance_indexes():
    """Create database indexes for faster wallet analysis queries"""
    try:
        from sqlalchemy import text
        with app.app_context():
            # Create composite indexes for common queries using proper SQLAlchemy syntax
            with db.engine.connect() as connection:
                try:
                    connection.execute(text("""
                        CREATE INDEX IF NOT EXISTS idx_wallet_scan_user_timestamp 
                        ON wallet_scan_history(user_id, scan_timestamp DESC);
                    """))
                    connection.commit()
                except Exception as e:
                    log_warn(f"Failed to create user_timestamp index: {e}")
                
                try:
                    connection.execute(text("""
                        CREATE INDEX IF NOT EXISTS idx_wallet_scan_address_period 
                        ON wallet_scan_history(wallet_address, time_period);
                    """))
                    connection.commit()
                except Exception as e:
                    log_warn(f"Failed to create address_period index: {e}")
                
                try:
                    connection.execute(text("""
                        CREATE INDEX IF NOT EXISTS idx_wallet_scan_success 
                        ON wallet_scan_history(analysis_success, scan_timestamp DESC);
                    """))
                    connection.commit()
                except Exception as e:
                    log_warn(f"Failed to create success index: {e}")
            
            log_info("Database indexes created for performance optimization")
    except Exception as e:
        log_warn(f"Failed to create database indexes: {e}")
        # Don't fail startup if indexes can't be created

# Validate admin credentials on startup
if not ADMIN_PASSWORD:
    log_error("WARNING: ADMIN_PASSWORD environment variable is not set!")
    log_error("Admin functionality will be disabled. Set ADMIN_PASSWORD to enable admin features.")
    log_error("Example: export ADMIN_PASSWORD='your_secure_password_here'")
    ADMIN_DISABLED = True
else:
    if len(ADMIN_PASSWORD) < 8:
        log_error("CRITICAL: ADMIN_PASSWORD must be at least 8 characters long!")
        raise ValueError("ADMIN_PASSWORD must be at least 8 characters long")
    ADMIN_DISABLED = False
    log_info(f"✅ Admin credentials configured - Username: {ADMIN_USERNAME}")

# Initialize database and create indexes
try:
    with app.app_context():
        db.create_all()
        
        # --- Ensure required columns exist BEFORE running any queries ---
        try:
            inspector = inspect(db.engine)
            if inspector.has_table('user'):
                user_columns = [col['name'] for col in inspector.get_columns('user')]
                if 'is_team' not in user_columns:
                    # Add the missing column with a safe default for existing rows
                    try:
                        with db.engine.connect() as connection:
                            # SQLite syntax
                            connection.execute(text('ALTER TABLE user ADD COLUMN is_team BOOLEAN NOT NULL DEFAULT 0'))
                            connection.commit()
                        log_info("✅ Added missing 'is_team' column to 'user' table via auto-migration")
                    except Exception as e:
                        # Column might already exist in some databases
                        if "duplicate column name" not in str(e).lower():
                            log_info(f"Note: is_team column might already exist: {e}")
                
                # Add dbot_wallet_id column if missing
                if 'dbot_wallet_id' not in user_columns:
                    try:
                        with db.engine.connect() as connection:
                            # SQLite syntax without quotes
                            connection.execute(text('ALTER TABLE user ADD COLUMN dbot_wallet_id VARCHAR(255)'))
                            connection.commit()
                        log_info("✅ Added missing 'dbot_wallet_id' column to 'user' table via auto-migration")
                    except Exception as e:
                        # Column might already exist or other error
                        if "duplicate column name" not in str(e).lower():
                            log_warn(f"Could not add dbot_wallet_id column: {e}")
                
                # Add has_dbot_access column if missing
                if 'has_dbot_access' not in user_columns:
                    try:
                        with db.engine.connect() as connection:
                            # SQLite syntax
                            connection.execute(text('ALTER TABLE user ADD COLUMN has_dbot_access BOOLEAN NOT NULL DEFAULT 0'))
                            connection.commit()
                        log_info("✅ Added missing 'has_dbot_access' column to 'user' table via auto-migration")
                    except Exception as e:
                        # Column might already exist or other error
                        if "duplicate column name" not in str(e).lower():
                            log_warn(f"Could not add has_dbot_access column: {e}")
                
                # Add dbot_api_key column if missing
                if 'dbot_api_key' not in user_columns:
                    try:
                        with db.engine.connect() as connection:
                            # SQLite syntax
                            connection.execute(text('ALTER TABLE user ADD COLUMN dbot_api_key VARCHAR(500)'))
                            connection.commit()
                        log_info("✅ Added missing 'dbot_api_key' column to 'user' table via auto-migration")
                    except Exception as e:
                        # Column might already exist or other error
                        if "duplicate column name" not in str(e).lower():
                            log_warn(f"Could not add dbot_api_key column: {e}")
        except Exception as mig_err:
            log_warn(f"⚠️ Early auto-migration failed: {mig_err}")
        
        # Clean up old hardcoded admin users and create new one
        try:
            if not ADMIN_DISABLED and ADMIN_PASSWORD:
                # First, disable any old hardcoded admin users that might conflict
                old_hardcoded_users = ["whadgod", "admin"]  # List of old hardcoded usernames
                for old_username in old_hardcoded_users:
                    if old_username != ADMIN_USERNAME:  # Don't modify if it's the same as current
                        old_user = User.query.filter_by(username=old_username).first()
                        if old_user:
                            log_info(f"🔒 Disabling old hardcoded admin user: {old_username}")
                            old_user.is_admin = False
                            old_user.is_active = False  # Deactivate the account
                            # Change password to something random so old password doesn't work
                            import secrets
                            random_password = secrets.token_urlsafe(32)
                            old_user.set_password(random_password)
                            log_info(f"🔐 Changed password for old user: {old_username}")
                
                # Now create or update the correct admin user
                admin_user = User.query.filter_by(username=ADMIN_USERNAME).first()
                if not admin_user:
                    admin_user = User(username=ADMIN_USERNAME, is_admin=True)
                    admin_user.set_password(ADMIN_PASSWORD)
                    db.session.add(admin_user)
                    db.session.commit()
                    log_info(f"✅ Created new admin user: {ADMIN_USERNAME}")
                else:
                    # Update existing admin user password and ensure admin status
                    admin_user.set_password(ADMIN_PASSWORD)
                    admin_user.is_admin = True
                    admin_user.is_active = True  # Ensure user is active
                    db.session.commit()
                    log_info(f"✅ Updated admin user credentials: {ADMIN_USERNAME}")
                
                # Final check: ensure no unauthorized users have admin privileges
                for old_username in old_hardcoded_users:
                    if old_username != ADMIN_USERNAME:
                        unauthorized_admin = User.query.filter_by(username=old_username, is_admin=True).first()
                        if unauthorized_admin:
                            log_info(f"🔒 Final cleanup: Removing admin privileges from: {unauthorized_admin.username}")
                            unauthorized_admin.is_admin = False
                            unauthorized_admin.is_active = False
                
            else:
                log_warn("⚠️ Admin user creation skipped - ADMIN_PASSWORD not set")
        except Exception as e:
            log_warn(f"Failed to create/update admin user: {e}")
            # Don't fail startup for admin user issues
        
        # Create performance indexes
        create_performance_indexes()
        
        # Initialize DBot database tables
        try:
            from core.dbot_helpers import init_dbot_tables
            init_dbot_tables()
            log_info("✅ DBot database tables initialized")
        except ImportError as e:
            log_warn(f"DBot database initialization skipped: {e}")
        except Exception as e:
            log_error(f"DBot database initialization failed: {e}")
        
        # Register DBot API blueprint after database is ready
        try:
            from api.dbot import dbot_api, create_dbot_routes
            # Initialize the routes with database
            create_dbot_routes(db)
            app.register_blueprint(dbot_api, url_prefix='/api/dbot')
            log_info("✅ DBot API blueprint registered successfully")
        except ImportError as e:
            log_warn(f"Failed to register DBot API blueprint: {e}")
        except Exception as e:
            log_error(f"DBot API blueprint registration failed: {e}")
        
        # Register Admin API blueprint after database is ready
        try:
            from api.admin import create_admin_routes
            admin_bp = create_admin_routes(db)
            app.register_blueprint(admin_bp)
            log_info("✅ Admin API blueprint registered successfully")
        except ImportError as e:
            log_warn(f"Failed to register Admin API blueprint: {e}")
        except Exception as e:
            log_error(f"Admin API blueprint registration failed: {e}")
        
        log_info("✅ Database initialization completed successfully")
except Exception as e:
    log_error(f"Database initialization failed: {e}")
    # Continue startup even if database setup fails for health checks
    log_warn("⚠️ Continuing startup without full database initialization")

# Cost-saving admin endpoints
@app.route('/admin/clear_cache', methods=['POST'])
@admin_required
def admin_clear_cache():
    """Clear all cached data to save memory"""
    try:
        # Clear the global analysis cache
        global_cache_count = len(wallet_cache.cache) if hasattr(wallet_cache, 'cache') else 0
        wallet_cache.cache.clear()
        
        # Force garbage collection
        import gc
        gc.collect()
        
        log_info(f"Admin {current_user.username} cleared cache ({global_cache_count} items)")
        return jsonify({
            'success': True,
            'message': f'Cache cleared successfully ({global_cache_count} items freed)',
            'items_cleared': global_cache_count
        })
        
    except Exception as e:
        log_error(f"Admin clear cache error: {str(e)}")
        return jsonify({'error': 'Failed to clear cache'}), 500

@app.route('/admin/memory_cleanup', methods=['POST'])
@admin_required  
def admin_memory_cleanup():
    """Comprehensive memory and file cleanup for cost savings"""
    try:
        from datetime import datetime, timedelta
        import gc
        
        # Get retention hours from request (default 6 hours)
        retention_hours = request.json.get('retention_hours', 6) if request.is_json else 6
        cutoff_time = datetime.now() - timedelta(hours=retention_hours)
        
        cleanup_stats = {
            'files_deleted': 0,
            'cache_items_cleared': 0,
            'memory_cleared': False,
            'errors': []
        }
        
        # 1. Clear cache
        cache_count = len(wallet_cache.cache) if hasattr(wallet_cache, 'cache') else 0
        wallet_cache.cache.clear()
        cleanup_stats['cache_items_cleared'] = cache_count
        cleanup_stats['memory_cleared'] = True
        
        # 2. Clean temp files
        temp_folders = ['temp_excel_files', 'user_wallets_scanned']
        
        for folder in temp_folders:
            if os.path.exists(folder):
                for filename in os.listdir(folder):
                    file_path = os.path.join(folder, filename)
                    try:
                        if os.path.isfile(file_path):
                            file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                            if file_time < cutoff_time:
                                os.remove(file_path)
                                cleanup_stats['files_deleted'] += 1
                    except Exception as e:
                        cleanup_stats['errors'].append(f"File {filename}: {str(e)}")
        
        # 3. Force garbage collection
        gc.collect()
        
        log_info(f"Admin {current_user.username} performed memory cleanup: {cleanup_stats['files_deleted']} files, {cleanup_stats['cache_items_cleared']} cache items")
        
        return jsonify({
            'success': True,
            'message': f'Cleanup completed: {cleanup_stats["files_deleted"]} files and {cleanup_stats["cache_items_cleared"]} cache items cleared',
            'stats': cleanup_stats
        })
        
    except Exception as e:
        log_error(f"Admin memory cleanup error: {str(e)}")
        return jsonify({'error': 'Failed to perform memory cleanup'}), 500

@app.route('/admin/cost_analysis', methods=['GET'])
@admin_required
def admin_cost_analysis():
    """Get real-time cost analysis and optimization recommendations"""
    try:
        import psutil
        import gc
        
        # Get system stats
        memory_info = psutil.virtual_memory()
        disk_info = psutil.disk_usage('.')
        
        # Calculate cache size
        cache_size = len(wallet_cache.cache) if hasattr(wallet_cache, 'cache') else 0
        
        # Count files in temp directories
        temp_folders = {
            'temp_excel_files': {'count': 0, 'size': 0},
            'user_wallets_scanned': {'count': 0, 'size': 0}
        }
        
        for folder_name, stats in temp_folders.items():
            if os.path.exists(folder_name):
                for filename in os.listdir(folder_name):
                    file_path = os.path.join(folder_name, filename)
                    if os.path.isfile(file_path):
                        stats['count'] += 1
                        stats['size'] += os.path.getsize(file_path)
        
        total_temp_size = sum(stats['size'] for stats in temp_folders.values())
        total_temp_count = sum(stats['count'] for stats in temp_folders.values())
        
        # Database stats
        total_scans = WalletScanHistory.query.count()
        total_users = User.query.count()
        
        # Generate recommendations
        recommendations = []
        cost_level = 'green'  # green, yellow, red
        
        if total_temp_size > 100 * 1024 * 1024:  # 100MB
            recommendations.append({
                'type': 'warning',
                'message': f'Large temp files detected ({total_temp_size / (1024*1024):.1f}MB). Consider cleanup.',
                'action': 'memory_cleanup'
            })
            cost_level = 'yellow'
        
        if total_temp_size > 500 * 1024 * 1024:  # 500MB
            recommendations.append({
                'type': 'critical',
                'message': f'Critical: Very large temp files ({total_temp_size / (1024*1024):.1f}MB). Immediate cleanup recommended.',
                'action': 'aggressive_cleanup'
            })
            cost_level = 'red'
        
        if cache_size > 500:
            recommendations.append({
                'type': 'info',
                'message': f'Large cache detected ({cache_size} items). Clearing could free memory.',
                'action': 'clear_cache'
            })
        
        if memory_info.percent > 80:
            recommendations.append({
                'type': 'critical',
                'message': f'High memory usage ({memory_info.percent:.1f}%). Consider cleanup.',
                'action': 'memory_cleanup'
            })
            cost_level = 'red'
        
        # Cost analysis
        cost_analysis = {
            'storage': {
                'temp_files_size_mb': round(total_temp_size / (1024*1024), 2),
                'temp_files_count': total_temp_count,
                'total_disk_used_gb': round((disk_info.total - disk_info.free) / (1024*1024*1024), 2),
                'breakdown': {
                    'temp_excel_files': {
                        'count': temp_folders['temp_excel_files']['count'],
                        'size_mb': round(temp_folders['temp_excel_files']['size'] / (1024*1024), 2)
                    },
                    'user_wallets_scanned': {
                        'count': temp_folders['user_wallets_scanned']['count'],
                        'size_mb': round(temp_folders['user_wallets_scanned']['size'] / (1024*1024), 2)
                    }
                }
            },
            'memory': {
                'cache_items': cache_size,
                'memory_usage_percent': round(memory_info.percent, 1),
                'memory_used_gb': round(memory_info.used / (1024*1024*1024), 2),
                'memory_available_gb': round(memory_info.available / (1024*1024*1024), 2)
            },
            'database': {
                'total_scans': total_scans,
                'total_users': total_users,
                'estimated_size_mb': round((total_scans * 0.5 + total_users * 0.1), 2)  # Rough estimate
            },
            'recommendations': recommendations,
            'cost_level': cost_level,
            'last_updated': datetime.now().isoformat()
        }
        
        return jsonify(cost_analysis)
        
    except Exception as e:
        log_error(f"Admin cost analysis error: {str(e)}")
        return jsonify({'error': 'Failed to analyze costs'}), 500

@app.route('/admin/dbot/settings')
@admin_required
def admin_dbot_settings():
    """DBot integration settings page"""
    return render_template('admin/dbot_settings_json.html')

@app.route('/dbot/settings')
@login_required
def dbot_settings():
    """DBot settings page for users with DBot access"""
    # Check if user has DBot access
    if not (hasattr(current_user, 'has_dbot_access') and current_user.has_dbot_access) and not current_user.is_administrator():
        flash('You need DBot access to view this page. Please contact an administrator.', 'warning')
        return redirect(url_for('index'))
    
    return render_template('admin/dbot_settings_json.html')

@ app.route('/multi_wallet')
@ login_required
def multi_wallet_page():
    """Render multi-wallet analysis page."""
    return render_template('pages/multi_wallet.html')

@ app.route('/analyze_multi', methods=['POST'])
@ login_required
def analyze_multi_wallets_root():
    """Batch analysis endpoint used by UI JS (simple / advanced)."""
    import time, os, asyncio
    from services.multi_wallet_analyzer import (
        MultiWalletAnalyzer,
        SimpleMultiWalletAnalyzer,
        generate_excel_report,
    )
    from services.wallet_analyzer import validate_solana_wallet
    from services.file_manager import FileManager

    file_manager = FileManager()

    data = request.get_json(silent=True) or {}
    wallet_addresses = data.get('wallet_addresses', [])
    time_period = str(data.get('time_period', '30D')).upper()
    mode = str(data.get('mode', 'simple')).lower()  # no auto on UI now

    # Validate list
    if not isinstance(wallet_addresses, list) or not wallet_addresses:
        return jsonify({'error': 'wallet_addresses must be a non-empty list'}), 400

    cleaned = []
    for addr in wallet_addresses:
        addr = str(addr).strip()
        if not validate_solana_wallet(addr):
            return jsonify({'error': f'Invalid Solana address: {addr}'}), 400
        if addr not in cleaned:
            cleaned.append(addr)

    if mode not in {'simple', 'advanced'}:
        return jsonify({'error': 'mode must be "simple" or "advanced"'}), 400

    if mode == 'advanced' and len(cleaned) > 10:
        return jsonify({'error': 'Advanced mode supports max 10 wallets'}), 400

    Analyzer = MultiWalletAnalyzer if mode == 'advanced' else SimpleMultiWalletAnalyzer
    analyzer = Analyzer(time_period=time_period.lower())

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        results = loop.run_until_complete(analyzer.analyze_wallets(cleaned))
    finally:
        loop.close()

    excel_filename = None
    try:
        # Use the same filename prefix that the /download route validates (whad_analysis_<username>_)
        ts = int(time.time())
        excel_basename = f"whad_analysis_{current_user.username}_multi_wallet_{ts}.xlsx"
        excel_path = asyncio.run(generate_excel_report(results, filename=excel_basename, mode=mode))
        if excel_path:
            safe_name = file_manager.get_safe_filename(os.path.basename(excel_path))
            final_path = os.path.join(file_manager.upload_folder, safe_name)
            os.replace(excel_path, final_path)
            file_manager.schedule_file_deletion(final_path, delay_minutes=30)
            excel_filename = os.path.basename(final_path)
    except Exception as exc:
        log_warn(f"Excel generation failed: {exc}")

    total = len(results)
    successful = sum(1 for r in results if r.success)
    failed = total - successful

    resp_results = []
    for r in results:
        if r.success:
            resp_results.append({
                'wallet_address': r.wallet_address,
                'copyability_score': r.summary_dict.get('copyability_score'),
                'score': r.score,
                'winrate': r.summary_dict.get('winrate'),
                'overall_roi': r.summary_dict.get('overall_roi'),
                'median_roi': r.summary_dict.get('median_trade_roi'),
                'avg_roi': r.summary_dict.get('avg_trade_roi'),
                'median_hold_time': r.summary_dict.get('median_hold_time_mins'),
                'entry_mcap': r.summary_dict.get('median_market_cap'),
                'total_trades': r.summary_dict.get('total_tokens_traded'),
                'time_period': time_period,
                'success': True,
                'avg_missed_profit': r.summary_dict.get('avg_missed_profit'),
                'median_missed_profit': r.summary_dict.get('median_missed_profit'),
            })
        else:
            resp_results.append({'wallet_address': r.wallet_address, 'success': False, 'error_message': r.error_message})

    return jsonify({
        'mode': mode,
        'total_wallets': total,
        'successful': successful,
        'failed': failed,
        'excel_filename': excel_filename,
        'results': resp_results,
    })

# Team Settings Routes
@app.route('/team/settings')
@login_required
def team_settings():
    """Team settings page for managing Discord webhook"""
    if not current_user.is_team_member():
        flash('Access denied. Team member privileges required.', 'error')
        return redirect(url_for('index'))
    
    return render_template('team/settings.html')

@app.route('/team/webhook', methods=['POST'])
@login_required
def update_team_webhook():
    """Update team member's Discord webhook URL"""
    if not current_user.is_team_member():
        return jsonify({'success': False, 'message': 'Access denied. Team member privileges required.'}), 403
    
    try:
        data = request.get_json()
        webhook_url = data.get('webhook_url', '').strip()
        
        # Set webhook (no validation as per requirements)
        current_user.set_discord_webhook(webhook_url)
        
        log_info(f"Team member {current_user.username} updated Discord webhook")
        return jsonify({'success': True, 'message': 'Discord webhook updated successfully'})
        
    except Exception as e:
        log_error(f"Error updating team webhook: {e}")
        return jsonify({'success': False, 'message': 'Failed to update webhook'}), 500

@app.route('/team/webhook', methods=['GET'])
@login_required
def get_team_webhook():
    """Get current team member's Discord webhook URL"""
    if not current_user.is_team_member():
        return jsonify({'success': False, 'message': 'Access denied. Team member privileges required.'}), 403
    
    try:
        webhook_url = current_user.get_discord_webhook()
        return jsonify({'success': True, 'webhook_url': webhook_url})
        
    except Exception as e:
        log_error(f"Error getting team webhook: {e}")
        return jsonify({'success': False, 'message': 'Failed to get webhook'}), 500

@app.route('/team/send_to_discord', methods=['POST'])
@login_required
def send_analysis_to_discord():
    """Send wallet analysis results to team member's Discord webhook"""
    if not current_user.is_team_member():
        return jsonify({'success': False, 'message': 'Access denied. Team member privileges required.'}), 403
    
    try:
        # Get webhook URL
        webhook_url = current_user.get_discord_webhook()
        if not webhook_url:
            return jsonify({'success': False, 'message': 'No Discord webhook configured. Please set up your webhook in Team Settings.'}), 400
        
        # Get analysis data from request
        data = request.get_json()
        analysis_data = data.get('analysis_data')
        chart_data_base64 = data.get('chart_data')  # Base64 encoded chart image
        excel_filename = data.get('excel_filename')

        if not analysis_data:
            return jsonify({'success': False, 'message': 'Analysis data is required'}), 400
        
        # Build excel path if provided
        excel_path = None
        if excel_filename:
            excel_path_candidate = os.path.join(UPLOAD_FOLDER, excel_filename)
            if os.path.exists(excel_path_candidate):
                excel_path = excel_path_candidate

        # Convert base64 chart to bytes if present
        chart_bytes = None
        if chart_data_base64:
            import base64
            try:
                chart_bytes = base64.b64decode(chart_data_base64)
            except Exception as e:
                log_warn(f"Failed to decode chart data: {e}")
        
        # Import and use Discord webhook service
        from services.discord_webhook_service import discord_webhook_service
        import asyncio
        
        # Send to Discord (handle async call in sync Flask route)
        success = asyncio.run(discord_webhook_service.send_analysis_to_webhook(
            webhook_url, 
            analysis_data, 
            chart_bytes,
            excel_path
        ))
        
        if success:
            log_info(f"Team member {current_user.username} sent analysis to Discord")
            return jsonify({'success': True, 'message': 'Analysis sent to Discord successfully!'})
        else:
            return jsonify({'success': False, 'message': 'Failed to send to Discord. Please check your webhook URL.'}), 500
            
    except Exception as e:
        log_error(f"Error sending to Discord: {e}")
        return jsonify({'success': False, 'message': 'Failed to send to Discord'}), 500

# ==========================================
# MAIN EXECUTION
# ==========================================

if __name__ == '__main__':
    log_info("Starting WHAD Web Interface with User Authentication and Admin Panel...")
    
    # Railway deployment - use PORT environment variable
    port = int(os.environ.get('PORT', 8080))
    debug_mode = os.environ.get('FLASK_ENV') != 'production'
    
    log_info(f"Starting server on port {port}, debug mode: {debug_mode}")
    app.run(debug=debug_mode, host='0.0.0.0', port=port) 