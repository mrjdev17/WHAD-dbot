from flask import Blueprint, request, jsonify
from datetime import datetime
import time
from ..services.market_data import ultra_fast_fetcher
from ..core.error_handling import handle_api_errors

market_bp = Blueprint('market', __name__)

@market_bp.route('/ohlcv/<token_address>', methods=['GET'])
@handle_api_errors
def get_ohlcv_data(token_address):
    """
    Get OHLCV (Open, High, Low, Close, Volume) data for a specific token
    
    Query Parameters:
    - from: Start timestamp in milliseconds (required)
    - to: End timestamp in milliseconds (required)
    - resolution: Time resolution (default: "1m")
    
    Returns:
    - List of candle data or error message
    """
    # Get query parameters
    from_time = request.args.get('from', type=int)
    to_time = request.args.get('to', type=int)
    
    # Validate required parameters
    if not from_time or not to_time:
        return jsonify({
            'success': False,
            'error': 'Missing required parameters: from and to timestamps'
        }), 400
    
    # Validate time range
    if from_time >= to_time:
        return jsonify({
            'success': False,
            'error': 'Invalid time range: from must be less than to'
        }), 400
    
    # Limit time range to prevent abuse (max 30 days)
    max_range_ms = 30 * 24 * 60 * 60 * 1000  # 30 days in milliseconds
    if (to_time - from_time) > max_range_ms:
        return jsonify({
            'success': False,
            'error': 'Time range too large. Maximum allowed is 30 days'
        }), 400
    
    try:
        # Fetch OHLCV data using ultra-fast fetcher
        candles = ultra_fast_fetcher.fetch_candles_ultra_fast(
            token_address=token_address,
            from_time=from_time,
            to_time=to_time
        )
        
        if candles is None:
            return jsonify({
                'success': False,
                'error': 'Failed to fetch OHLCV data'
            }), 404
        
        # Parse and format candle data
        formatted_candles = []
        for candle in candles:
            if isinstance(candle, dict):
                # Dict format
                formatted_candles.append({
                    'time': candle.get('time', 0),
                    'open': float(candle.get('open', 0)),
                    'high': float(candle.get('high', 0)),
                    'low': float(candle.get('low', 0)),
                    'close': float(candle.get('close', 0)),
                    'volume': float(candle.get('volume', 0)),
                    'market_cap': float(candle.get('market_cap', 0))
                })
            elif isinstance(candle, list) and len(candle) >= 6:
                # List format: [timestamp, open, high, low, close, volume, market_cap?, ...]
                formatted_candles.append({
                    'time': candle[0],
                    'open': float(candle[1]),
                    'high': float(candle[2]),
                    'low': float(candle[3]),
                    'close': float(candle[4]),
                    'volume': float(candle[5]),
                    'market_cap': float(candle[6]) if len(candle) > 6 else 0
                })
        
        return jsonify({
            'success': True,
            'data': {
                'token_address': token_address,
                'from': from_time,
                'to': to_time,
                'candle_count': len(formatted_candles),
                'candles': formatted_candles
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Internal server error: {str(e)}'
        }), 500

@market_bp.route('/ohlcv/batch', methods=['POST'])
@handle_api_errors
def get_batch_ohlcv_data():
    """
    Get OHLCV data for multiple tokens in parallel
    
    Request Body:
    {
        "requests": [
            {
                "token_address": "...",
                "from_time": 123456789000,
                "to_time": 123456789999
            },
            ...
        ]
    }
    
    Returns:
    - Dictionary mapping token addresses to their candle data
    """
    data = request.get_json()
    
    if not data or 'requests' not in data:
        return jsonify({
            'success': False,
            'error': 'Missing requests in request body'
        }), 400
    
    requests_list = data['requests']
    
    # Validate requests
    if not isinstance(requests_list, list) or len(requests_list) == 0:
        return jsonify({
            'success': False,
            'error': 'requests must be a non-empty list'
        }), 400
    
    # Limit batch size to prevent abuse
    if len(requests_list) > 50:
        return jsonify({
            'success': False,
            'error': 'Too many requests. Maximum allowed is 50 per batch'
        }), 400
    
    # Validate each request
    for req in requests_list:
        if not isinstance(req, dict):
            return jsonify({
                'success': False,
                'error': 'Each request must be an object'
            }), 400
        
        if 'token_address' not in req or 'from_time' not in req or 'to_time' not in req:
            return jsonify({
                'success': False,
                'error': 'Each request must have token_address, from_time, and to_time'
            }), 400
    
    try:
        # Fetch all OHLCV data in parallel
        start_time = time.time()
        results = ultra_fast_fetcher.fetch_multiple_parallel(
            token_requests=requests_list,
            max_workers=20
        )
        fetch_time = time.time() - start_time
        
        # Format results
        formatted_results = {}
        successful_count = 0
        
        for token_address, candles in results.items():
            if candles is not None:
                successful_count += 1
                formatted_candles = []
                
                for candle in candles:
                    if isinstance(candle, dict):
                        formatted_candles.append({
                            'time': candle.get('time', 0),
                            'open': float(candle.get('open', 0)),
                            'high': float(candle.get('high', 0)),
                            'low': float(candle.get('low', 0)),
                            'close': float(candle.get('close', 0)),
                            'volume': float(candle.get('volume', 0)),
                            'market_cap': float(candle.get('market_cap', 0))
                        })
                    elif isinstance(candle, list) and len(candle) >= 6:
                        formatted_candles.append({
                            'time': candle[0],
                            'open': float(candle[1]),
                            'high': float(candle[2]),
                            'low': float(candle[3]),
                            'close': float(candle[4]),
                            'volume': float(candle[5]),
                            'market_cap': float(candle[6]) if len(candle) > 6 else 0
                        })
                
                formatted_results[token_address] = formatted_candles
            else:
                formatted_results[token_address] = None
        
        return jsonify({
            'success': True,
            'data': {
                'results': formatted_results,
                'stats': {
                    'total_requested': len(requests_list),
                    'successful': successful_count,
                    'failed': len(requests_list) - successful_count,
                    'fetch_time_seconds': round(fetch_time, 2)
                }
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Internal server error: {str(e)}'
        }), 500