"""
Parallel Token Fetcher Service
Optimizes token data fetching by processing multiple tokens concurrently
"""
import asyncio
from typing import List, Tuple, Dict, Any, Optional
import time
from concurrent.futures import ThreadPoolExecutor
import logging

logger = logging.getLogger(__name__)


class ParallelTokenFetcher:
    """Service for fetching token data in parallel"""
    
    def __init__(self, max_workers: int = 10):
        self.max_workers = max_workers
        self.stats = {
            'total_fetches': 0,
            'successful_fetches': 0,
            'failed_fetches': 0,
            'total_time': 0
        }
    
    def reset_stats(self):
        """Reset statistics for a new run"""
        self.stats = {
            'total_fetches': 0,
            'successful_fetches': 0,
            'failed_fetches': 0,
            'total_time': 0
        }
    
    async def fetch_all_token_data(
        self, 
        positions: List[Dict[str, Any]], 
        gmgn_service: Any,
        position_index_map: Dict[int, int]
    ) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
        """
        Fetch trades and info for all positions in parallel
        
        Args:
            positions: List of position dictionaries containing token and wallet info
            gmgn_service: GMGN API service instance
            position_index_map: Mapping of position indices
            
        Returns:
            List of tuples containing (trades_result, info_result) for each position
        """
        start_time = time.time()
        results = []
        
        # Create tasks for all positions
        tasks = []
        for position in positions:
            token_address = position.get('token_address', position.get('tokenAddress', position.get('contract_address')))
            wallet_address = position.get('wallet_address', position.get('walletAddress', position.get('_wallet_address')))
            
            if token_address and wallet_address:
                # Create tasks for both trades and info
                trades_task = self._fetch_with_error_handling(
                    gmgn_service.fetch_token_trades,
                    token_address,
                    wallet_address
                )
                info_task = self._fetch_with_error_handling(
                    gmgn_service.fetch_token_info,
                    token_address
                )
                tasks.append((trades_task, info_task))
            else:
                # Add error tasks for invalid positions
                error_task = self._return_none()
                tasks.append((error_task, error_task))
        
        # Execute all tasks concurrently
        if tasks:
            # Flatten the list of task pairs
            all_tasks = []
            for trades_task, info_task in tasks:
                if trades_task:
                    all_tasks.append(trades_task)
                else:
                    all_tasks.append(asyncio.create_task(self._return_none()))
                    
                if info_task:
                    all_tasks.append(info_task)
                else:
                    all_tasks.append(asyncio.create_task(self._return_none()))
            
            # Wait for all tasks to complete
            completed_results = await asyncio.gather(*all_tasks, return_exceptions=True)
            
            # Group results back into pairs
            for i in range(0, len(completed_results), 2):
                trades_result = completed_results[i]
                info_result = completed_results[i + 1] if i + 1 < len(completed_results) else None
                
                # Handle exceptions
                if isinstance(trades_result, Exception):
                    logger.error(f"Error fetching trades: {trades_result}")
                    trades_result = {'success': False, 'error': str(trades_result), 'trades': []}
                    self.stats['failed_fetches'] += 1
                else:
                    self.stats['successful_fetches'] += 1
                
                if isinstance(info_result, Exception):
                    logger.error(f"Error fetching info: {info_result}")
                    info_result = {'success': False, 'error': str(info_result), 'total_supply': 0}
                    self.stats['failed_fetches'] += 1
                else:
                    self.stats['successful_fetches'] += 1
                
                results.append((trades_result, info_result))
                self.stats['total_fetches'] += 2
        
        self.stats['total_time'] = time.time() - start_time
        logger.info(f"Parallel fetch completed: {self.stats['successful_fetches']} successful, "
                   f"{self.stats['failed_fetches']} failed, {self.stats['total_time']:.2f}s total")
        
        return results
    
    async def _fetch_with_error_handling(self, fetch_func, *args, **kwargs):
        """Wrapper to handle errors during fetching"""
        try:
            return await fetch_func(*args, **kwargs)
        except Exception as e:
            logger.error(f"Error in parallel fetch: {e}")
            raise
    
    async def _return_none(self):
        """Helper to return error dict for invalid positions"""
        return {'success': False, 'error': 'Invalid position - no contract or wallet address', 'trades': []}
    
    def get_stats(self) -> Dict[str, Any]:
        """Get current statistics"""
        return self.stats.copy()


# Create a singleton instance
parallel_token_fetcher = ParallelTokenFetcher()