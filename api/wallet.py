"""
Wallet Analysis Routes
Handles wallet analysis, Excel generation, and file downloads
"""
import asyncio
import os
import time
from flask import Blueprint, request, jsonify, send_file
from flask_login import login_required, current_user

from services.wallet_analyzer import ImprovedWalletAnalyzer, analyze_wallet_performance_fast
from services.file_manager import FileManager
from services.cache_manager import get_cache
from services.enhanced_tp_service import EnhancedTPService
from services.capture_rate_service import capture_tracker
from services.data_validation_service import DataValidator, ValidationSchemas, ValidationError
from legacy_whad import log_info, log_error, log_warn


def create_wallet_routes(db):
    """Create wallet analysis routes blueprint"""
    
    # Import models
    from models.wallet_scan import init_wallet_scan_model
    WalletScanHistory = init_wallet_scan_model(db)
    
    wallet_bp = Blueprint('wallet', __name__)
    file_manager = FileManager()
    
    @wallet_bp.route('/analyze', methods=['POST'])
    @login_required
    def analyze_wallet():
        """Analyze a single wallet"""
        try:
            data = request.get_json()
            
            # Validate request data
            try:
                validated_data = ValidationSchemas.validate_request(
                    data, ValidationSchemas.WALLET_ANALYSIS_REQUEST
                )
                wallet_address = validated_data['wallet_address']
                time_period = validated_data.get('time_period', '7D')
            except ValidationError as e:
                return jsonify({'error': str(e)}), 400
            
            # Track analysis initiation for capture rate
            session_id = request.headers.get('X-Session-Id') or None
            asyncio.create_task(capture_tracker.track_action(
                user_id=str(current_user.id),
                wallet_id=wallet_address,
                action_type='analysis_initiated',
                metadata={'time_period': time_period},
                session_id=session_id
            ))
            
            # Check cache first
            cache = get_cache()
            if cache:
                cached_result = cache.get(wallet_address, time_period)
                if cached_result:
                    # Ensure cached results have tp_recommendations
                    if 'tp_recommendations' in cached_result:
                        log_info(f"Returning cached result for {wallet_address[:8]}...")
                        return jsonify(cached_result)
                    else:
                        # Invalidate cache if tp_recommendations is missing
                        log_info(f"Cached result missing tp_recommendations, recalculating for {wallet_address[:8]}...")
                        cache.remove(wallet_address, time_period)
            
            # Perform analysis
            analyzer = ImprovedWalletAnalyzer()
            
            # Run async analysis
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(
                    analyzer.analyze_wallet(wallet_address, time_period, current_user.username)
                )
            finally:
                loop.close()
            
            # Convert to dict for JSON response
            result_dict = result.to_dict()
            
            # Ensure trades are included in the response for debugging
            if hasattr(result, 'trades') and result.trades:
                log_info(f"Including {len(result.trades)} trades in response for {wallet_address[:8]}...")
            else:
                log_warn(f"No trades found in result for {wallet_address[:8]}...")
            
            # Add GMGN data to response
            gmgn_data = getattr(result, 'gmgn_data', None) or getattr(result, '_gmgn_data', None)
            if gmgn_data:
                result_dict['gmgn_data'] = gmgn_data
                log_info(f"Added GMGN data to response: SOL balance {gmgn_data.get('sol_balance', 0):.4f}, Tags: {gmgn_data.get('tags', [])}")
            
            # Calculate and add TP recommendations
            try:
                tp_service = EnhancedTPService()
                
                # Convert trades from result to the format expected by TP service
                trades_data = []
                if hasattr(result, 'trades') and result.trades:
                    for trade in result.trades:
                        # Convert TradeData object to dict format expected by TP service
                        trade_dict = {
                            'status': trade.status,
                            'position_pnl_roi_percent': trade.position_pnl_roi_percent,
                            'actual_missed_profit_percent': trade.actual_missed_profit_percent,
                            'hold_time_hours': trade.hold_time_minutes_current_or_final / 60.0 if trade.hold_time_minutes_current_or_final else 0
                        }
                        trades_data.append(trade_dict)
                    log_info(f"Passing {len(trades_data)} trades to TP service for {wallet_address[:8]}...")
                else:
                    log_warn(f"No trades data available for TP calculation for {wallet_address[:8]}...")
                
                # Build summary dict from result metrics
                summary_dict = {
                    'winrate': result.metrics.winrate,
                    'avg_trade_roi': result.metrics.avg_trade_roi,
                    'total_tokens_traded': result.metrics.total_tokens_traded,
                    'current_streak': getattr(result.metrics, 'current_streak', 0),
                    'roi_p10': getattr(result.metrics, 'roi_p10', 0),
                    'roi_p25': getattr(result.metrics, 'roi_p25', 0),
                    'roi_p50': result.metrics.median_trade_roi,
                    'roi_p75': getattr(result.metrics, 'roi_p75', 0),
                    'roi_p90': getattr(result.metrics, 'roi_p90', 0),
                    'median_hold_time_mins': result.metrics.median_hold_time_mins
                }
                
                tp_recommendations = tp_service.calculate_advanced_tp_recommendations(summary_dict, trades_data)
                result_dict['tp_recommendations'] = tp_recommendations
                
                # Log the capture rate for debugging
                if 'personalization_data' in tp_recommendations:
                    capture_rate = tp_recommendations['personalization_data'].get('capture_rate', 0)
                    log_info(f"TP recommendations calculated for {wallet_address[:8]}... - Capture rate: {capture_rate}%")
                
            except Exception as e:
                log_warn(f"Failed to calculate TP recommendations: {e}")
                # Add default TP recommendations to prevent frontend errors
                result_dict['tp_recommendations'] = {
                    'personalization_data': {
                        'capture_rate': 50,  # Better default value
                        'trades_analyzed': result.metrics.total_tokens_traded,
                        'avg_realized_profit': result.metrics.avg_trade_roi,
                        'avg_missed_profit': 50
                    },
                    'clear_decision': 'USE_TP',
                    'decision_reason': 'Insufficient data for personalized analysis - using defaults',
                    'decision_confidence': 40,  # Fixed confidence value instead of N/A
                    'dynamic': {
                        'tp_levels': [1.5, 2.0, 3.0, 5.0, 8.0, 15.0],
                        'tp_percentages': [50, 100, 200, 400, 700, 1400],
                        'sell_percentages': [15, 15, 20, 20, 20, 10],
                        'formatted_tps': [],
                        'moonbag_percent': 0,
                        'strategy_type': 'Dynamic (Default)'
                    },
                    'conservative': {
                        'tp_levels': [1.3, 1.6, 2.0, 2.5, 3.5, 5.0],
                        'tp_percentages': [30, 60, 100, 150, 250, 400],
                        'sell_percentages': [20, 20, 20, 20, 15, 5],
                        'formatted_tps': [],
                        'moonbag_percent': 0,
                        'strategy_type': 'Conservative (Default)'
                    },
                    'trader_profile': 'Unknown',
                    'avg_missed_profit': 0,
                    'median_missed_profit': 0
                }
            
            # Cache the result
            if cache:
                cache.set(wallet_address, time_period, result_dict)
            
            # Save to database
            try:
                scan_record = WalletScanHistory(
                    wallet_address=wallet_address,
                    user_id=current_user.id,
                    username=current_user.username,
                    time_period=time_period,
                    pnl=result.metrics.total_realized_pnl_usd + result.metrics.total_unrealized_pnl_usd,
                    roi=result.metrics.overall_roi,
                    total_trades=result.metrics.total_tokens_traded,
                    wins=result.metrics.winning_trades,
                    losses=result.metrics.losing_trades,
                    win_rate=result.metrics.winrate,
                    score=result.score.total_score,
                    median_roi=result.metrics.median_trade_roi,
                    avg_roi=result.metrics.avg_trade_roi,
                    median_hold_time=result.metrics.median_hold_time_mins / 60.0,  # Convert to hours
                    entry_mcap=result.metrics.median_market_cap,
                    analysis_success=True,
                    excel_filename=os.path.basename(result.excel_file_path) if result.excel_file_path else None
                )
                db.session.add(scan_record)
                db.session.commit()
                
                log_info(f"Saved analysis record for {wallet_address[:8]}... by {current_user.username}")
                
            except Exception as e:
                log_warn(f"Failed to save analysis record: {e}")
                db.session.rollback()
            
            # Schedule file cleanup if Excel was generated
            if result.excel_file_path:
                file_manager.schedule_file_deletion(result.excel_file_path, delay_minutes=30)
            
            # Track successful analysis completion
            asyncio.create_task(capture_tracker.track_action(
                user_id=str(current_user.id),
                wallet_id=wallet_address,
                action_type='analysis_completed',
                metadata={
                    'time_period': time_period,
                    'score': result.score.total_score,
                    'win_rate': result.metrics.winrate,
                    'roi': result.metrics.overall_roi,
                    'has_excel': bool(result.excel_file_path)
                },
                session_id=session_id
            ))
            
            log_info(f"Wallet analysis completed for {wallet_address[:8]}... by {current_user.username}")
            return jsonify(result_dict)
            
        except Exception as e:
            log_error(f"Wallet analysis error: {str(e)}")
            
            # Save failed analysis record
            try:
                if 'wallet_address' in locals() and 'time_period' in locals():
                    scan_record = WalletScanHistory(
                        wallet_address=wallet_address,
                        user_id=current_user.id,
                        username=current_user.username,
                        time_period=time_period,
                        analysis_success=False,
                        error_message=str(e)
                    )
                    db.session.add(scan_record)
                    db.session.commit()
            except:
                pass
            
            return jsonify({'error': f'Analysis failed: {str(e)}'}), 500
    
    @wallet_bp.route('/download/<filename>')
    @login_required
    def download_file(filename):
        """Download generated Excel file"""
        try:
            file_path = file_manager.get_file_path(filename)
            
            if not file_path:
                log_warn(f"File not found for download: {filename}")
                return jsonify({'error': 'File not found or expired'}), 404
            
            log_info(f"User {current_user.username} downloading file: {filename}")
            
            # Track file download for capture rate
            # Extract wallet address from filename if possible
            wallet_address = ""
            if "_" in filename:
                parts = filename.split("_")
                if len(parts) >= 4:
                    wallet_address = parts[3]  # Assuming format: whad_analysis_username_wallet_timestamp.xlsx
            
            session_id = request.headers.get('X-Session-Id') or None
            asyncio.create_task(capture_tracker.track_action(
                user_id=str(current_user.id),
                wallet_id=wallet_address,
                action_type='file_downloaded',
                metadata={'filename': filename},
                session_id=session_id
            ))
            
            # Schedule immediate deletion after download
            file_manager.delete_file_immediately(file_path)
            
            return send_file(
                file_path,
                as_attachment=True,
                download_name=filename,
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            
        except Exception as e:
            log_error(f"File download error: {str(e)}")
            return jsonify({'error': 'Download failed'}), 500
    
    @wallet_bp.route('/get_recent_scans', methods=['GET'])
    @login_required
    def get_recent_scans():
        """Get recent wallet scans for current user"""
        try:
            page = request.args.get('page', 1, type=int)
            per_page = min(request.args.get('per_page', 20, type=int), 100)
            
            # Query recent scans for current user
            scans_query = WalletScanHistory.query.filter_by(
                user_id=current_user.id
            ).order_by(WalletScanHistory.scan_timestamp.desc())
            
            # Paginate results
            scans_paginated = scans_query.paginate(
                page=page, per_page=per_page, error_out=False
            )
            
            scans_data = []
            for scan in scans_paginated.items:
                scan_dict = scan.to_dict()
                # Add additional computed fields
                scan_dict['wallet_short'] = scan.wallet_address[:8] + "..."
                scan_dict['time_ago'] = _get_time_ago(scan.scan_timestamp)
                scans_data.append(scan_dict)
            
            return jsonify({
                'scans': scans_data,
                'pagination': {
                    'page': page,
                    'pages': scans_paginated.pages,
                    'per_page': per_page,
                    'total': scans_paginated.total,
                    'has_next': scans_paginated.has_next,
                    'has_prev': scans_paginated.has_prev
                }
            })
            
        except Exception as e:
            log_error(f"Error fetching recent scans: {str(e)}")
            return jsonify({'error': 'Failed to fetch scan history'}), 500
    
    @wallet_bp.route('/analyze_multi', methods=['POST'])
    @login_required
    def analyze_multi_wallets():
        """Batch analyse multiple wallets (simple or advanced)."""
        import os, time, asyncio, math
        from services.multi_wallet_analyzer import (
            MultiWalletAnalyzer,
            SimpleMultiWalletAnalyzer,
            generate_excel_report,
        )
        from services.wallet_analyzer import validate_solana_wallet

        data = request.get_json(silent=True) or {}
        wallet_addresses = data.get('wallet_addresses', [])
        time_period = str(data.get('time_period', '30D')).upper()
        mode = str(data.get('mode', 'simple')).lower()

        # Basic checks
        if not isinstance(wallet_addresses, list) or not wallet_addresses:
            return jsonify({'error': 'wallet_addresses must be a non-empty list'}), 400

        # Deduplicate & validate addresses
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

        analyzer_cls = MultiWalletAnalyzer if mode == 'advanced' else SimpleMultiWalletAnalyzer
        analyzer = analyzer_cls(time_period=time_period.lower())

        # Run async analysis
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            results = loop.run_until_complete(analyzer.analyze_wallets(cleaned))
        finally:
            loop.close()

        # Generate Excel if any successes
        excel_filename = None
        try:
            ts = int(time.time())
            excel_basename = f"multi_wallet_{ts}.xlsx"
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
            if r.success and r.summary_dict:
                # Map fields to match history page format exactly
                summary = r.summary_dict
                
                # Debug logging
                log_info(f"[DEBUG] Wallet {r.wallet_address[:8]}... analysis successful")
                log_info(f"[DEBUG] Summary keys: {list(summary.keys())}")
                log_info(f"[DEBUG] ROI: {summary.get('overall_roi')}, Win Rate: {summary.get('winrate')}, Trades: {summary.get('total_tokens_traded')}")
                log_info(f"[DEBUG] Copy Score: {summary.get('copyability_score')}, Median ROI: {summary.get('median_trade_roi')}, Avg ROI: {summary.get('avg_trade_roi')}")
                
                # Safely extract values with proper null/NaN handling
                def safe_float(value, default=0.0):
                    if value is None or value == 'N/A':
                        return default
                    try:
                        float_val = float(value)
                        if math.isnan(float_val) or math.isinf(float_val):
                            return default
                        return float_val
                    except (ValueError, TypeError):
                        return default
                
                def safe_int(value, default=0):
                    if value is None or value == 'N/A':
                        return default
                    try:
                        return int(value)
                    except (ValueError, TypeError):
                        return default
                
                result_data = {
                    'wallet_address': r.wallet_address,
                    'time_period': time_period,
                    'roi': safe_float(summary.get('overall_roi', 0)),
                    'win_rate': safe_float(summary.get('winrate', 0)),
                    'copy_score': summary.get('copyability_score', 0),
                    'total_trades': safe_int(summary.get('total_tokens_traded', 0)),
                    'median_roi': safe_float(summary.get('median_trade_roi', 0)),
                    'avg_roi': safe_float(summary.get('avg_trade_roi', 0)),
                    'median_hold_time': safe_float(summary.get('median_hold_time_mins', 0)),
                    'entry_mcap': safe_float(summary.get('median_market_cap', 0)),
                    'winning_trades': safe_int(summary.get('winning_trades', 0)),
                    'losing_trades': safe_int(summary.get('losing_trades', 0)),
                    'created_at': time.strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
                    'success': True
                }
                log_info(f"[DEBUG] API Response data: {result_data}")
                resp_results.append(result_data)
            else:
                log_warn(f"[DEBUG] Wallet {r.wallet_address[:8]}... analysis failed: {r.error_message}")
                resp_results.append({
                    'wallet_address': r.wallet_address, 
                    'success': False, 
                    'error_message': r.error_message
                })

        return jsonify({
            'mode': mode,
            'total_wallets': total,
            'successful': successful,
            'failed': failed,
            'excel_filename': excel_filename,
            'results': resp_results,
        })
    
    def _get_time_ago(timestamp):
        """Get human-readable time ago string"""
        try:
            from datetime import datetime, timezone
            now = datetime.now(timezone.utc)
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            
            diff = now - timestamp
            
            if diff.days > 0:
                return f"{diff.days} day{'s' if diff.days != 1 else ''} ago"
            elif diff.seconds > 3600:
                hours = diff.seconds // 3600
                return f"{hours} hour{'s' if hours != 1 else ''} ago"
            elif diff.seconds > 60:
                minutes = diff.seconds // 60
                return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
            else:
                return "Just now"
        except:
            return "Unknown"
    
    @wallet_bp.route('/debug/token-trades', methods=['POST'])
    @login_required
    def debug_token_trades():
        """Debug endpoint to test GMGN token trades API"""
        try:
            data = request.get_json()
            token_address = data.get('token_address')
            wallet_address = data.get('wallet_address')
            
            if not token_address or not wallet_address:
                return jsonify({
                    'error': 'Both token_address and wallet_address are required'
                }), 400
            
            log_info(f"Debug: Testing token trades API for token {token_address[:8]}... and wallet {wallet_address[:8]}...")
            
            # Import required services
            from services.gmgn_api_service import get_gmgn_service
            import asyncio
            
            # Fetch token info first
            async def fetch_debug_data():
                gmgn_service = get_gmgn_service()
                
                # Fetch token info
                log_info("Debug: Fetching token info...")
                token_info = await gmgn_service.fetch_token_info(token_address)
                
                # Fetch token trades
                log_info("Debug: Fetching token trades...")
                trades_result = await gmgn_service.fetch_token_trades(token_address, wallet_address)
                
                return token_info, trades_result
            
            # Run async function
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                token_info, trades_result = loop.run_until_complete(fetch_debug_data())
            finally:
                loop.close()
            
            # Process results
            response = {
                'token_address': token_address,
                'wallet_address': wallet_address,
                'token_info': {
                    'success': token_info.get('success', False),
                    'total_supply': token_info.get('total_supply', 0),
                    'error': token_info.get('error') if not token_info.get('success') else None
                },
                'trades': {
                    'success': trades_result.get('success', False),
                    'trade_count': len(trades_result.get('trades', [])),
                    'error': trades_result.get('error') if not trades_result.get('success') else None
                }
            }
            
            # If trades were fetched, analyze them
            if trades_result.get('success') and trades_result.get('trades'):
                trades = trades_result['trades']
                
                # Count buy/sell trades
                buy_trades = [t for t in trades if t.get('event') == 'buy']
                sell_trades = [t for t in trades if t.get('event') == 'sell']
                
                response['trades']['analysis'] = {
                    'buy_count': len(buy_trades),
                    'sell_count': len(sell_trades),
                    'first_buy': buy_trades[0] if buy_trades else None,
                    'last_sell': sell_trades[-1] if sell_trades else None,
                    'trade_types': list(set(t.get('event', 'unknown') for t in trades))
                }
                
                # Calculate what MC would be
                total_supply = token_info.get('total_supply', 0)
                if total_supply > 0 and buy_trades:
                    first_price = float(buy_trades[0].get('price_usd', 0))
                    if first_price > 0:
                        first_mc = total_supply * first_price
                        response['trades']['analysis']['calculated_first_entry_mc'] = {
                            'value': first_mc,
                            'formatted': f"${first_mc / 1_000_000:.2f}M" if first_mc >= 1_000_000 else f"${first_mc / 1_000:.2f}K"
                        }
                
            log_info(f"Debug: Token trades test completed - {response}")
            return jsonify(response)
            
        except Exception as e:
            log_error(f"Debug token trades error: {str(e)}")
            import traceback
            return jsonify({
                'error': str(e),
                'traceback': traceback.format_exc()
            }), 500
    
    return wallet_bp 