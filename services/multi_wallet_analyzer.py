from __future__ import annotations

"""Multi-wallet analysis service for the web (WHAD-v2).

This module is a *light* adaptation of the Discord-bot code. It provides:

1. `MultiWalletAnalyzer`  – detailed analysis, ≤10 addresses, generates rich Excel.
2. `SimpleMultiWalletAnalyzer` – summary-only, up to ~1 000 addresses.
3. `generate_excel_report` – convenience coroutine to build the workbook via the
   existing helpers in ``legacy_whad``.

The public API returns `MultiWalletAnalysisResult` objects so that the caller
(api route, background task, …) can decide how to persist or serialize the data.
The implementation relies solely on ``legacy_whad`` – no additional external
services are required.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Callable, Awaitable
import asyncio
import time

# Legacy helper imports (keeps coupling low)
from legacy_whad import (
    WalletPaginator,
    calculate_metrics,
    format_results_as_dict,
    calculate_wallet_score_and_labels,
    calculate_advanced_tp_recommendations,
    generate_enhanced_multi_wallet_excel,
    generate_simple_multi_wallet_excel_with_advanced_styling,
    WalletClassification,
    run_blocking,
    log_info,
    log_warn,
    log_error,
)

__all__ = [
    "MultiWalletAnalysisResult",
    "MultiWalletAnalyzer",
    "SimpleMultiWalletAnalyzer",
    "generate_excel_report",
]


# ---------------------------------------------------------------------------
# Result container -----------------------------------------------------------

@dataclass
class MultiWalletAnalysisResult:
    """Container for the result of analysing *one* wallet."""

    wallet_address: str
    success: bool
    # ───────────── failure details ─────────────
    error_message: Optional[str] = None
    # ───────────── success details ─────────────
    summary_dict: Optional[Dict[str, Any]] = None
    raw_data: Optional[List[Dict[str, Any]]] = None  # Only kept in advanced mode
    best_period: Optional[str] = None
    analysis_time: float = 0.0
    score: float = 0.0

    # Convenience helpers ---------------------------------------------------
    @property
    def short_addr(self) -> str:
        return f"{self.wallet_address[:6]}…{self.wallet_address[-4:]}" if len(self.wallet_address) > 12 else self.wallet_address


# ---------------------------------------------------------------------------
# Typing for an *optional* async progress callback ---------------------------

# Callback signature: (completed, successful, failed, current_wallet, step) -> Awaitable[None]
ProgressCallback = Callable[[int, int, int, str, str], Awaitable[None]]


# ---------------------------------------------------------------------------
# Advanced analyser ----------------------------------------------------------

class MultiWalletAnalyzer:
    """Heavyweight analyser (rich metrics, TP recommendations, Excel sheets)."""

    def __init__(self, max_workers: int = 3, time_period: str = "30d") -> None:
        # Candidates per API request are low, but we keep a safety cap of 5.
        self.max_workers = min(max_workers, 5)
        self.time_period = time_period
        self.analysis_periods: List[str] = [time_period]

    # ........................... internal helpers ..........................
    async def _analyse_one(
        self, wallet_address: str, cb: ProgressCallback | None = None
    ) -> MultiWalletAnalysisResult:
        start = time.time()
        period = self.analysis_periods[0]

        try:
            if cb:
                await cb(0, 0, 0, wallet_address, "📡 Fetching data…")

            # Fetch
            try:
                paginator = WalletPaginator(wallet_address, time_period=period, verbose=False)
                raw = await asyncio.wait_for(run_blocking(paginator.fetch_all), timeout=25.0)
            except asyncio.TimeoutError:
                return MultiWalletAnalysisResult(wallet_address, False, "Timeout 25 s", analysis_time=time.time() - start)

            if not raw:
                return MultiWalletAnalysisResult(wallet_address, False, "No data", analysis_time=time.time() - start)

            # Metrics
            if cb:
                await cb(0, 0, 0, wallet_address, "🧮 Metrics…")
            metrics = calculate_metrics(raw)
            
            # Enhanced debugging for metrics calculation
            log_info(f"[DEBUG] Advanced Analyzer - Raw data entries: {len(raw)}")
            log_info(f"[DEBUG] Advanced Analyzer - Calculated metrics: tokens={metrics.get('total_token_positions', 0)}, open_pos={metrics.get('num_open_positions_with_cost', 0)}")
            log_info(f"[DEBUG] Advanced Analyzer - Investment: ${metrics.get('overall_total_investment', 0):.2f}, Return: ${metrics.get('overall_total_return_value', 0):.2f}")
            log_info(f"[DEBUG] Advanced Analyzer - PnL list length: {len(metrics.get('position_pnl_usd_list', []))}")
            log_info(f"[DEBUG] Advanced Analyzer - ROI list length: {len(metrics.get('position_roi_ratio_list', []))}")
            
            if metrics.get("total_token_positions", 0) == 0 and metrics.get("num_open_positions_with_cost", 0) == 0:
                log_warn(f"[DEBUG] Advanced Analyzer - Wallet {wallet_address[:8]}... has no trading activity")
                return MultiWalletAnalysisResult(wallet_address, False, "No trading activity", analysis_time=time.time() - start)

            # Summary
            if cb:
                await cb(0, 0, 0, wallet_address, "📊 Summary…")
            summary = format_results_as_dict(metrics, wallet_address, period)
            summary.update(calculate_wallet_score_and_labels(summary, period))

            # ------------------------------------------------------------
            # Fetch OHLCV-based TP recommendations & missed-profit stats
            # ------------------------------------------------------------
            try:
                # This is CPU / IO bound → run in executor
                tp_recs = await run_blocking(
                    calculate_advanced_tp_recommendations, summary, raw
                )
                if isinstance(tp_recs, dict):
                    summary["tp_recommendations"] = tp_recs
                    # Surface key missed-profit figures for easy access
                    summary["avg_missed_profit"] = tp_recs.get("avg_missed_profit")
                    summary["median_missed_profit"] = tp_recs.get("median_missed_profit")
            except Exception as exc:
                log_warn(f"[MWA] TP recommendation calc failed for {wallet_address[:8]}…: {exc}")

            # More lenient filtering - only exclude completely inactive wallets
            profile = summary.get("profile_label", "")
            trades = summary.get("total_tokens_traded", 0)
            
            # Debug logging for advanced analyzer
            log_info(f"[DEBUG] Advanced Analyzer - Wallet {wallet_address[:8]}... processed {len(raw)} transactions")
            log_info(f"[DEBUG] Advanced Analyzer - Metrics: tokens_traded={metrics.get('total_token_positions', 0)}")
            log_info(f"[DEBUG] Advanced Analyzer - Summary ROI: {summary.get('overall_roi')}, WinRate: {summary.get('winrate')}, Trades: {summary.get('total_tokens_traded')}")
            log_info(f"[DEBUG] Advanced Analyzer - Copy Score: {summary.get('copyability_score')}, Median ROI: {summary.get('median_trade_roi')}, Avg ROI: {summary.get('avg_trade_roi')}")
            
            if profile == WalletClassification.INACTIVE.value and trades == 0:
                log_warn(f"[DEBUG] Wallet {wallet_address[:8]}... marked as inactive with 0 trades")
                return MultiWalletAnalysisResult(wallet_address, False, "Inactive wallet", analysis_time=time.time() - start)
            
            # Allow Portfolio Holders through - they might have valuable data
            if profile == WalletClassification.PORTFOLIO_HOLDER.value:
                log_info(f"[DEBUG] Wallet {wallet_address[:8]}... is Portfolio Holder, allowing through")

            return MultiWalletAnalysisResult(
                wallet_address=wallet_address,
                success=True,
                summary_dict=summary,
                raw_data=raw,
                best_period=period,
                analysis_time=time.time() - start,
                score=summary.get("copyability_score", 0),
            )

        except Exception as exc:  # pylint: disable=broad-except
            log_error(f"[MWA] Error for {wallet_address[:8]}…: {exc}")
            return MultiWalletAnalysisResult(wallet_address, False, str(exc), analysis_time=time.time() - start)

    # ........................... public API .................................
    async def analyze_wallets(
        self, wallet_addresses: List[str], progress_callback: ProgressCallback | None = None
    ) -> List[MultiWalletAnalysisResult]:
        results: List[MultiWalletAnalysisResult] = []
        completed = successful = failed = 0

        for idx, addr in enumerate(wallet_addresses):
            if progress_callback:
                await progress_callback(completed, successful, failed, addr, "🔍 Start…")

            res = await self._analyse_one(addr, progress_callback)
            results.append(res)

            completed += 1
            if res.success:
                successful += 1
            else:
                failed += 1

            if progress_callback:
                emoji = "✅" if res.success else "❌"
                await progress_callback(completed, successful, failed, addr, f"{emoji} Done")

            # Respectful pause (not after final wallet)
            if idx < len(wallet_addresses) - 1:
                await asyncio.sleep(1.0)

        return results


# ---------------------------------------------------------------------------
# Simple analyser ------------------------------------------------------------

class SimpleMultiWalletAnalyzer:
    """Summary-only analyser optimised for large lists (≤1 000 wallets)."""

    def __init__(self, time_period: str = "30d") -> None:
        self.time_period = time_period
        self.analysis_periods: List[str] = [time_period]

    async def _analyse_one(
        self, wallet_address: str, cb: ProgressCallback | None = None
    ) -> MultiWalletAnalysisResult:
        start = time.time()
        period = self.analysis_periods[0]

        try:
            if cb:
                await cb(0, 0, 0, wallet_address, "📡 Fetching…")
            try:
                paginator = WalletPaginator(wallet_address, time_period=period, verbose=False)
                raw = await asyncio.wait_for(run_blocking(paginator.fetch_all), timeout=15.0)
            except asyncio.TimeoutError:
                return MultiWalletAnalysisResult(wallet_address, False, "Timeout 15 s", analysis_time=time.time() - start)

            if not raw:
                return MultiWalletAnalysisResult(wallet_address, False, "No data", analysis_time=time.time() - start)

            metrics = calculate_metrics(raw)
            
            # Enhanced debugging for metrics calculation
            log_info(f"[DEBUG] Simple Analyzer - Raw data entries: {len(raw)}")
            log_info(f"[DEBUG] Simple Analyzer - Calculated metrics: tokens={metrics.get('total_token_positions', 0)}, open_pos={metrics.get('num_open_positions_with_cost', 0)}")
            log_info(f"[DEBUG] Simple Analyzer - Investment: ${metrics.get('overall_total_investment', 0):.2f}, Return: ${metrics.get('overall_total_return_value', 0):.2f}")
            log_info(f"[DEBUG] Simple Analyzer - PnL list length: {len(metrics.get('position_pnl_usd_list', []))}")
            log_info(f"[DEBUG] Simple Analyzer - ROI list length: {len(metrics.get('position_roi_ratio_list', []))}")
            
            if metrics.get("total_token_positions", 0) == 0 and metrics.get("num_open_positions_with_cost", 0) == 0:
                log_warn(f"[DEBUG] Simple Analyzer - Wallet {wallet_address[:8]}... has no trading activity")
                return MultiWalletAnalysisResult(wallet_address, False, "No trading activity", analysis_time=time.time() - start)

            summary = format_results_as_dict(metrics, wallet_address, period)
            summary.update(calculate_wallet_score_and_labels(summary, period))
            
            # Debug logging
            log_info(f"[DEBUG] Simple Analyzer - Wallet {wallet_address[:8]}... processed {len(raw)} transactions")
            log_info(f"[DEBUG] Simple Analyzer - Metrics: tokens_traded={metrics.get('total_token_positions', 0)}")
            log_info(f"[DEBUG] Simple Analyzer - Summary ROI: {summary.get('overall_roi')}, WinRate: {summary.get('winrate')}, Trades: {summary.get('total_tokens_traded')}")
            log_info(f"[DEBUG] Simple Analyzer - Copy Score: {summary.get('copyability_score')}, Median ROI: {summary.get('median_trade_roi')}, Avg ROI: {summary.get('avg_trade_roi')}")

            profile = summary.get("profile_label", "")
            trades = summary.get("total_tokens_traded", 0)
            
            # More lenient filtering - only exclude completely inactive wallets
            if profile == WalletClassification.INACTIVE.value and trades == 0:
                log_warn(f"[DEBUG] Wallet {wallet_address[:8]}... marked as inactive with 0 trades")
                return MultiWalletAnalysisResult(wallet_address, False, "Inactive wallet", analysis_time=time.time() - start)
            
            # Allow Portfolio Holders through - they might have valuable data
            if profile == WalletClassification.PORTFOLIO_HOLDER.value:
                log_info(f"[DEBUG] Wallet {wallet_address[:8]}... is Portfolio Holder, allowing through")

            return MultiWalletAnalysisResult(
                wallet_address=wallet_address,
                success=True,
                summary_dict=summary,
                analysis_time=time.time() - start,
                score=summary.get("copyability_score", 0),
            )
        except Exception as exc:  # pylint: disable=broad-except
            return MultiWalletAnalysisResult(wallet_address, False, str(exc), analysis_time=time.time() - start)

    # ...............................................................
    async def analyze_wallets(
        self, wallet_addresses: List[str], progress_callback: ProgressCallback | None = None
    ) -> List[MultiWalletAnalysisResult]:
        results: List[MultiWalletAnalysisResult] = []
        completed = successful = failed = 0

        sem = asyncio.Semaphore(min(10, len(wallet_addresses)))

        async def _runner(addr: str) -> MultiWalletAnalysisResult:
            async with sem:
                if progress_callback:
                    await progress_callback(completed, successful, failed, addr, "🔍 Start…")
                return await self._analyse_one(addr, progress_callback)

        batch_size = 50
        for i in range(0, len(wallet_addresses), batch_size):
            batch = wallet_addresses[i : i + batch_size]
            batch_res = await asyncio.gather(*[_runner(a) for a in batch])
            for addr, res in zip(batch, batch_res):
                results.append(res)
                completed += 1
                if res.success:
                    successful += 1
                else:
                    failed += 1

                if progress_callback:
                    emoji = "✅" if res.success else "❌"
                    await progress_callback(completed, successful, failed, addr, f"{emoji} Done")

            if i + batch_size < len(wallet_addresses):
                await asyncio.sleep(0.1)

        return results


# ---------------------------------------------------------------------------
# Excel helper ---------------------------------------------------------------

async def generate_excel_report(
    results: List[MultiWalletAnalysisResult], *, filename: str, mode: str = "simple"
) -> Optional[str]:
    """Create an Excel workbook from multi-wallet results.

    mode="advanced" → overview + individual sheets (needs RAW data).
    mode="simple"   → overview sheet only.
    """

    successes = [r for r in results if r.success and r.summary_dict]
    if not successes:
        return None

    if mode == "advanced":
        payload = [
            {"summary_dict": r.summary_dict, "raw_data": r.raw_data or [], "wallet_address": r.wallet_address}
            for r in successes
        ]
        return await run_blocking(generate_enhanced_multi_wallet_excel, payload, filename)

    # simple
    summaries = [r.summary_dict for r in successes]
    return await run_blocking(generate_simple_multi_wallet_excel_with_advanced_styling, summaries, filename) 