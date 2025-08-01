"""
Request Batching Service
Batches multiple API requests for improved performance and reduced rate limiting
"""
import asyncio
import time
from typing import Dict, List, Optional, Callable, Any, Tuple
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from legacy_whad import log_info, log_warn, log_error


@dataclass
class BatchRequest:
    """Represents a single request in a batch"""
    id: str
    endpoint: str
    params: Dict
    callback: Optional[Callable] = None
    timestamp: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()


class RequestBatcher:
    """Batches requests to optimize API calls"""
    
    def __init__(self, batch_size: int = 10, batch_window: float = 1.0):
        """
        Initialize the request batcher
        
        Args:
            batch_size: Maximum number of requests per batch
            batch_window: Time window in seconds to collect requests
        """
        self.batch_size = batch_size
        self.batch_window = batch_window
        
        # Request queues per endpoint
        self.request_queues = defaultdict(list)
        self.request_futures = {}
        
        # Batch processing state
        self.processing = False
        self.batch_processors = {}
        
        # Statistics
        self.stats = {
            'total_requests': 0,
            'total_batches': 0,
            'requests_saved': 0
        }
    
    async def add_request(self, endpoint: str, request_id: str, params: Dict) -> Any:
        """
        Add a request to the batch queue
        
        Args:
            endpoint: API endpoint
            request_id: Unique identifier for the request
            params: Request parameters
            
        Returns:
            Future that will be resolved when the batch is processed
        """
        # Create future for this request
        future = asyncio.Future()
        
        # Create batch request
        request = BatchRequest(
            id=request_id,
            endpoint=endpoint,
            params=params
        )
        
        # Add to queue
        self.request_queues[endpoint].append(request)
        self.request_futures[request_id] = future
        self.stats['total_requests'] += 1
        
        # Start batch processor if not running
        if endpoint not in self.batch_processors or self.batch_processors[endpoint].done():
            self.batch_processors[endpoint] = asyncio.create_task(
                self._process_endpoint_batches(endpoint)
            )
        
        # Wait for result
        return await future
    
    async def _process_endpoint_batches(self, endpoint: str):
        """Process batches for a specific endpoint"""
        log_info(f"Starting batch processor for {endpoint}")
        
        while True:
            try:
                # Wait for batch window or until we have enough requests
                await asyncio.sleep(self.batch_window)
                
                queue = self.request_queues[endpoint]
                if not queue:
                    # No requests, stop processor
                    break
                
                # Process in batches
                while queue:
                    # Get batch
                    batch = queue[:self.batch_size]
                    queue[:self.batch_size] = []
                    
                    if len(batch) > 1:
                        self.stats['requests_saved'] += len(batch) - 1
                    
                    # Process batch
                    await self._process_batch(endpoint, batch)
                    self.stats['total_batches'] += 1
                    
            except Exception as e:
                log_error(f"Error in batch processor for {endpoint}: {e}")
                # Fail all pending requests
                for request in queue:
                    if request.id in self.request_futures:
                        self.request_futures[request.id].set_exception(e)
                queue.clear()
                break
        
        log_info(f"Batch processor for {endpoint} stopped")
    
    async def _process_batch(self, endpoint: str, batch: List[BatchRequest]):
        """Process a single batch of requests"""
        try:
            # Determine batch strategy based on endpoint
            if endpoint == 'wallet_stats':
                results = await self._batch_wallet_stats(batch)
            elif endpoint == 'token_trades':
                results = await self._batch_token_trades(batch)
            elif endpoint == 'token_info':
                results = await self._batch_token_info(batch)
            else:
                # Default: process individually
                results = await self._process_individually(endpoint, batch)
            
            # Resolve futures
            for request, result in zip(batch, results):
                if request.id in self.request_futures:
                    if isinstance(result, Exception):
                        self.request_futures[request.id].set_exception(result)
                    else:
                        self.request_futures[request.id].set_result(result)
                    del self.request_futures[request.id]
                    
        except Exception as e:
            log_error(f"Batch processing error for {endpoint}: {e}")
            # Fail all requests in batch
            for request in batch:
                if request.id in self.request_futures:
                    self.request_futures[request.id].set_exception(e)
                    del self.request_futures[request.id]
    
    async def _batch_wallet_stats(self, batch: List[BatchRequest]) -> List[Any]:
        """Batch wallet stats requests"""
        from services.gmgn_api_service import get_gmgn_service
        
        # Extract unique wallet addresses
        wallet_addresses = []
        address_to_requests = defaultdict(list)
        
        for request in batch:
            address = request.params.get('wallet_address')
            if address:
                if address not in address_to_requests:
                    wallet_addresses.append(address)
                address_to_requests[address].append(request)
        
        log_info(f"Batching {len(batch)} wallet stats requests into {len(wallet_addresses)} unique addresses")
        
        # Fetch all unique addresses
        gmgn_service = get_gmgn_service()
        period = batch[0].params.get('period', '7d') if batch else '7d'
        
        results_map = await gmgn_service.fetch_multiple_wallet_stats(wallet_addresses, period)
        
        # Map results back to requests
        results = []
        for request in batch:
            address = request.params.get('wallet_address')
            if address in results_map:
                results.append(results_map[address])
            else:
                results.append(Exception(f"No data for wallet {address}"))
        
        return results
    
    async def _batch_token_trades(self, batch: List[BatchRequest]) -> List[Any]:
        """Batch token trades requests"""
        # Group by token address
        token_groups = defaultdict(list)
        
        for request in batch:
            token = request.params.get('token_address')
            if token:
                token_groups[token].append(request)
        
        log_info(f"Batching {len(batch)} token trades requests for {len(token_groups)} tokens")
        
        # Process each token group
        all_results = {}
        
        for token_address, requests in token_groups.items():
            # Get all unique wallets for this token
            wallets = list(set(r.params.get('wallet_address') for r in requests if r.params.get('wallet_address')))
            
            # Fetch trades for this token (can potentially optimize further)
            from services.gmgn_api_service import get_gmgn_service
            gmgn_service = get_gmgn_service()
            
            # For now, fetch individually (could be optimized with a bulk endpoint)
            for wallet in wallets:
                try:
                    result = await gmgn_service.fetch_token_trades(token_address, wallet)
                    all_results[(token_address, wallet)] = result
                except Exception as e:
                    all_results[(token_address, wallet)] = e
        
        # Map results back
        results = []
        for request in batch:
            key = (request.params.get('token_address'), request.params.get('wallet_address'))
            if key in all_results:
                results.append(all_results[key])
            else:
                results.append(Exception("Failed to fetch trades"))
        
        return results
    
    async def _batch_token_info(self, batch: List[BatchRequest]) -> List[Any]:
        """Batch token info requests"""
        # Extract unique token addresses
        token_addresses = []
        address_to_requests = defaultdict(list)
        
        for request in batch:
            address = request.params.get('token_address')
            if address and address not in address_to_requests:
                token_addresses.append(address)
            if address:
                address_to_requests[address].append(request)
        
        log_info(f"Batching {len(batch)} token info requests for {len(token_addresses)} unique tokens")
        
        # Fetch all token infos in parallel
        from services.gmgn_api_service import get_gmgn_service
        gmgn_service = get_gmgn_service()
        
        tasks = [gmgn_service.fetch_token_info(addr) for addr in token_addresses]
        token_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Create results map
        results_map = {}
        for addr, result in zip(token_addresses, token_results):
            results_map[addr] = result
        
        # Map results back to requests
        results = []
        for request in batch:
            address = request.params.get('token_address')
            if address in results_map:
                results.append(results_map[address])
            else:
                results.append(Exception(f"No data for token {address}"))
        
        return results
    
    async def _process_individually(self, endpoint: str, batch: List[BatchRequest]) -> List[Any]:
        """Process requests individually when batching is not possible"""
        log_info(f"Processing {len(batch)} requests individually for {endpoint}")
        
        results = []
        for request in batch:
            try:
                # This would call the actual API
                result = {'endpoint': endpoint, 'params': request.params, 'mock': True}
                results.append(result)
            except Exception as e:
                results.append(e)
        
        return results
    
    def get_stats(self) -> Dict[str, Any]:
        """Get batching statistics"""
        efficiency = 0.0
        if self.stats['total_requests'] > 0:
            actual_calls = self.stats['total_requests'] - self.stats['requests_saved']
            efficiency = (self.stats['requests_saved'] / self.stats['total_requests']) * 100
        
        return {
            'total_requests': self.stats['total_requests'],
            'total_batches': self.stats['total_batches'],
            'requests_saved': self.stats['requests_saved'],
            'efficiency_percent': round(efficiency, 1),
            'average_batch_size': round(self.stats['total_requests'] / max(1, self.stats['total_batches']), 1)
        }
    
    async def flush_all(self):
        """Flush all pending requests immediately"""
        tasks = []
        
        for endpoint, queue in self.request_queues.items():
            if queue:
                # Process remaining requests
                batch = queue[:]
                queue.clear()
                tasks.append(self._process_batch(endpoint, batch))
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


# Global request batcher
request_batcher = RequestBatcher()


# Convenience functions
async def batch_wallet_stats(wallet_addresses: List[str], period: str = '7d') -> Dict[str, Dict]:
    """Batch fetch wallet stats"""
    tasks = []
    
    for address in wallet_addresses:
        task = request_batcher.add_request(
            'wallet_stats',
            f"wallet_{address}_{period}",
            {'wallet_address': address, 'period': period}
        )
        tasks.append(task)
    
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Create results dictionary
    results_dict = {}
    for address, result in zip(wallet_addresses, results):
        if isinstance(result, Exception):
            log_error(f"Failed to fetch stats for {address}: {result}")
            results_dict[address] = {'error': str(result)}
        else:
            results_dict[address] = result
    
    return results_dict


async def batch_token_info(token_addresses: List[str]) -> Dict[str, Dict]:
    """Batch fetch token information"""
    tasks = []
    
    for address in token_addresses:
        task = request_batcher.add_request(
            'token_info',
            f"token_{address}",
            {'token_address': address}
        )
        tasks.append(task)
    
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Create results dictionary
    results_dict = {}
    for address, result in zip(token_addresses, results):
        if isinstance(result, Exception):
            log_error(f"Failed to fetch info for token {address}: {result}")
            results_dict[address] = {'error': str(result)}
        else:
            results_dict[address] = result
    
    return results_dict