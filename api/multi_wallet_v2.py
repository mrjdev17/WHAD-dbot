from __future__ import annotations

from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required, current_user
import asyncio, time, math, os

from services.multi_wallet_analyzer import SimpleMultiWalletAnalyzer, MultiWalletAnalyzer, generate_excel_report
from services.wallet_analyzer import validate_solana_wallet
from legacy_whad import log_info, log_warn
from services.file_manager import FileManager

multi_wallet_v2_bp = Blueprint('multi_wallet_v2', __name__, url_prefix='/api/v2')


def _safe_float(val: object, default: float = 0.0) -> float:
    if val in (None, 'N/A'):
        return default
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except (ValueError, TypeError):
        return default


def _safe_int(val: object, default: int = 0) -> int:
    if val in (None, 'N/A'):
        return default
    try:
        return int(val)
    except (ValueError, TypeError):
        return default


@multi_wallet_v2_bp.route('/multi_wallet', methods=['POST'])
@login_required
def analyze_multi_wallets_v2():
    """Streamlined multi-wallet analysis (JSON only, no Excel)."""
    data = request.get_json(silent=True) or {}
    wallet_addresses = data.get('wallet_addresses', [])
    time_period = str(data.get('time_period', '30D')).upper()
    mode = str(data.get('mode', 'simple')).lower()

    if not isinstance(wallet_addresses, list) or not wallet_addresses:
        return jsonify({'error': 'wallet_addresses must be non-empty list'}), 400

    cleaned: list[str] = []
    for addr in wallet_addresses:
        addr = str(addr).strip()
        if not validate_solana_wallet(addr):
            return jsonify({'error': f'Invalid Solana address: {addr}'}), 400
        if addr not in cleaned:
            cleaned.append(addr)

    analyzer_cls = MultiWalletAnalyzer if mode == 'advanced' else SimpleMultiWalletAnalyzer
    analyzer = analyzer_cls(time_period=time_period.lower())

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        results = loop.run_until_complete(analyzer.analyze_wallets(cleaned))
    finally:
        loop.close()

    response_items = []
    for res in results:
        if not res.success or not res.summary_dict:
            response_items.append({'wallet_address': res.wallet_address, 'success': False, 'error_message': res.error_message})
            continue

        s = res.summary_dict
        item = {
            'wallet_address': res.wallet_address,
            'time_period': time_period,
            'success': True,
            # primary metrics
            'roi': _safe_float(s.get('overall_roi')),
            'median_roi': _safe_float(s.get('median_trade_roi')),
            'avg_roi': _safe_float(s.get('avg_trade_roi')),
            'total_trades': _safe_int(s.get('total_tokens_traded')),
            'winning_trades': _safe_int(s.get('winning_trades')),
            'losing_trades': _safe_int(s.get('losing_trades')),
            # win-rate with fallback to alt
            'win_rate': _safe_float(s.get('winrate', s.get('alt_winrate', 0.0))),
            'copy_score': _safe_float(s.get('copyability_score')),
            'median_hold_time': _safe_float(s.get('median_hold_time_mins')),
            'entry_mcap': _safe_float(s.get('median_market_cap')),
            'avg_missed_profit': _safe_float(s.get('avg_missed_profit')),
            'median_missed_profit': _safe_float(s.get('median_missed_profit')),
            # Advanced mode specific fields
            'profile_label': s.get('profile_label', 'Unknown Trader'),
            'tp_recommendations': s.get('tp_recommendations') if mode == 'advanced' else None,
        }
        response_items.append(item)

    total = len(response_items)
    successful = sum(1 for x in response_items if x.get('success'))
    failed = total - successful

    excel_filename = None
    if successful > 0:
        try:
            ts = int(time.time())
            # Align filename with /download route expectations
            excel_basename = f"whad_analysis_{current_user.username}_multi_wallet_{ts}.xlsx"
            excel_path = asyncio.run(generate_excel_report(results, filename=excel_basename, mode=mode))
            if excel_path:
                fm = current_app.config.get('FILE_MANAGER') or FileManager()
                safe_name = fm.get_safe_filename(os.path.basename(excel_path))
                final_path = os.path.join(fm.upload_folder, safe_name)
                os.replace(excel_path, final_path)
                fm.schedule_file_deletion(final_path, delay_minutes=30)
                excel_filename = os.path.basename(final_path)
        except Exception as exc:
            log_warn(f"Excel generation failed: {exc}")

    return jsonify({
        'mode': mode,
        'total_wallets': total,
        'successful': successful,
        'failed': failed,
        'excel_filename': excel_filename,
        'results': response_items,
    }) 