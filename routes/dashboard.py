"""
WHAD Analytics - Dashboard Routes
Main application routes for wallet analysis and dashboard
"""

from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
import asyncio
from datetime import datetime, timezone

# Import existing functionality
from legacy_whad import (
    calculate_metrics, format_results_as_dict,
    calculate_wallet_score_and_labels, generate_excel_analysis_file,
    sanitize_username_for_filename, log_info, log_error,
    run_blocking
)
from core.validation import validate_wallet_address, validate_time_period, ValidationError
from core.error_handling import WHADException, safe_execution

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@login_required
def index():
    """Main dashboard page"""
    return render_template('pages/dashboard.html', use_charts=True)

@dashboard_bp.route('/analyze', methods=['POST'])
@login_required
def analyze_wallet():
    """Analyze wallet performance"""
    try:
        # Get form data
        wallet_address = request.json.get('wallet_address', '').strip()
        time_period = request.json.get('time_period', '30d')
        
        # Validate inputs
        if not validate_wallet_address(wallet_address):
            return jsonify({
                'success': False,
                'error': 'Invalid wallet address format'
            }), 400
            
        if not validate_time_period(time_period):
            return jsonify({
                'success': False,
                'error': 'Invalid time period'
            }), 400
        
        log_info(f"🔍 Starting analysis for wallet: {wallet_address[:8]}...{wallet_address[-4:]} ({time_period})")
        
        # Run analysis asynchronously
        result = run_blocking(analyze_wallet_async(wallet_address, time_period, current_user.username))
        
        if result.get('success'):
            # Store scan history
            from app import WalletScanHistory, db
            scan_record = WalletScanHistory(
                wallet_address=wallet_address,
                user_id=current_user.id,
                username=current_user.username,
                time_period=time_period,
                pnl=result.get('pnl', 0),
                roi=result.get('roi', 0),
                total_trades=result.get('total_trades', 0),
                wins=result.get('wins', 0),
                losses=result.get('losses', 0),
                win_rate=result.get('win_rate', 0),
                score=result.get('score', 0),
                median_roi=result.get('median_roi', 0),
                avg_roi=result.get('avg_roi', 0),
                median_hold_time=result.get('median_hold_time', 0),
                entry_mcap=result.get('entry_mcap', 0),
                analysis_success=True,
                excel_filename=result.get('excel_filename')
            )
            
            db.session.add(scan_record)
            db.session.commit()
            
            log_info(f"✅ Analysis completed successfully for {wallet_address[:8]}...{wallet_address[-4:]}")
            return jsonify(result)
        else:
            # Store failed scan
            from app import WalletScanHistory, db
            scan_record = WalletScanHistory(
                wallet_address=wallet_address,
                user_id=current_user.id,
                username=current_user.username,
                time_period=time_period,
                analysis_success=False,
                error_message=result.get('error', 'Unknown error')
            )
            
            db.session.add(scan_record)
            db.session.commit()
            
            return jsonify(result), 500
            
    except ValidationError as e:
        log_error(f"Validation error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400
    except Exception as e:
        log_error(f"Analysis error: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error during analysis'
        }), 500

@dashboard_bp.route('/get_user_stats')
@login_required
def get_user_stats():
    """Get user statistics for dashboard"""
    try:
        from app import WalletScanHistory, db
        from sqlalchemy import func
        
        # Get user's scan statistics
        stats = db.session.query(
            func.count(WalletScanHistory.id).label('total_scans'),
            func.avg(WalletScanHistory.score).label('avg_score'),
            func.sum(WalletScanHistory.analysis_success.cast(db.Integer)).label('successful_scans')
        ).filter(
            WalletScanHistory.user_id == current_user.id
        ).first()
        
        # Get watchlist count
        watchlist = current_user.get_watchlist()
        watchlist_count = len(watchlist) if watchlist else 0
        
        # Calculate success rate
        total_scans = stats.total_scans or 0
        successful_scans = stats.successful_scans or 0
        success_rate = (successful_scans / total_scans * 100) if total_scans > 0 else 0
        
        return jsonify({
            'success': True,
            'data': {
                'total_scans': total_scans,
                'avg_score': stats.avg_score or 0,
                'watchlist_count': watchlist_count,
                'success_rate': success_rate
            }
        })
        
    except Exception as e:
        log_error(f"Error getting user stats: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to load user statistics'
        }), 500

@dashboard_bp.route('/multi_wallet')
@login_required
def multi_wallet_page():
    """Render multi-wallet analysis page."""
    return render_template('pages/multi_wallet.html')

async def analyze_wallet_async(wallet_address: str, time_period: str, username: str = "user"):
    """Asynchronous wallet analysis function"""
    try:
        # Import the analyzer
        from app import ImprovedWalletAnalyzer
        analyzer = ImprovedWalletAnalyzer()
        
        # Analyze wallet
        analysis_result = await analyzer.analyze_wallet(wallet_address, time_period, username)
        
        if analysis_result.success:
            # Generate Excel file
            excel_filename = generate_excel_analysis_file(
                analysis_result.trades,
                analysis_result.metrics,
                analysis_result.classification,
                username,
                wallet_address
            )
            
            # Format response
            return {
                'success': True,
                'wallet_address': wallet_address,
                'time_period': time_period,
                'pnl': analysis_result.metrics.total_pnl,
                'roi': analysis_result.metrics.total_roi,
                'total_trades': analysis_result.metrics.total_trades,
                'wins': analysis_result.metrics.total_wins,
                'losses': analysis_result.metrics.total_losses,
                'win_rate': analysis_result.metrics.win_rate,
                'score': analysis_result.classification.score,
                'median_roi': analysis_result.metrics.median_roi,
                'avg_roi': analysis_result.metrics.avg_roi,
                'median_hold_time': analysis_result.metrics.median_hold_time_hours,
                'entry_mcap': analysis_result.metrics.avg_entry_mcap,
                'excel_filename': excel_filename,
                'excel_url': f'/download/{excel_filename}' if excel_filename else None,
                'classification': {
                    'score': analysis_result.classification.score,
                    'label': analysis_result.classification.label,
                    'description': analysis_result.classification.description
                }
            }
        else:
            return {
                'success': False,
                'error': analysis_result.error_message or 'Analysis failed'
            }
            
    except Exception as e:
        log_error(f"Analysis error for {wallet_address}: {e}")
        return {
            'success': False,
            'error': f'Analysis failed: {str(e)}'
        } 