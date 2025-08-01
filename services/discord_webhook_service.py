"""
Discord Webhook Service for WHAD Team Members
Replicates the exact format from the main Discord bot
"""

import requests
import json
import math
import os
import io
from datetime import datetime, timezone
from typing import Optional, Dict, Any
import asyncio

from core.logging_config import log_info, log_error, log_warn


class DiscordWebhookService:
    """Service to send wallet analysis results to Discord via webhook"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({'Content-Type': 'application/json'})
    
    def format_discord_time(self, minutes_val):
        """Format time for Discord display - exact replica from main bot"""
        if minutes_val is None or not isinstance(minutes_val, (int, float)) or math.isnan(minutes_val):
            return "N/A"
        
        if minutes_val == 0:
            return "0m"
        elif minutes_val < 1:
            return f"{minutes_val * 60:.0f}s"
        elif minutes_val < 60:
            return f"{minutes_val:.1f}m"
        elif minutes_val < 1440:
            return f"{minutes_val / 60:.1f}h"
        else:
            return f"{minutes_val / 1440:.1f}d"
    
    def get_embed_color(self, score: float) -> int:
        """Get embed color based on copyability score"""
        if score >= 70:
            return 0x2ecc71  # Green for high score
        elif score >= 40:
            return 0xf39c12  # Orange for medium score
        else:
            return 0xe74c3c  # Red for low score
    
    def create_analysis_embed(self, analysis_result: Dict[str, Any]) -> Dict[str, Any]:
        """Create Discord embed with exact format from main bot"""
        
        # Extract data from analysis result
        wallet_addr = analysis_result.get('wallet_address', '')
        short_wallet_addr = f"{wallet_addr[:6]}...{wallet_addr[-4:]}" if len(wallet_addr) > 10 else wallet_addr
        
        # Extract metrics
        score = analysis_result.get('copyability_score', 0)
        winrate = analysis_result.get('winrate', 0)
        overall_roi = analysis_result.get('overall_roi', 0)
        median_trade_roi = analysis_result.get('median_trade_roi', 0)
        avg_trade_roi = analysis_result.get('avg_trade_roi', 0)
        median_hold_time_mins = analysis_result.get('median_hold_time_mins', 0)
        total_tokens_traded = analysis_result.get('total_tokens_traded', 0)
        last_trade = analysis_result.get('last_trade', 'N/A')
        median_market_cap = analysis_result.get('median_market_cap', 0)
        total_realized_pnl_usd = analysis_result.get('total_realized_pnl_usd', 0)
        total_unrealized_pnl_usd = analysis_result.get('total_unrealized_pnl_usd', 0)
        num_open_positions = analysis_result.get('num_open_positions', 0)
        net_pnl_sum_components_usd = analysis_result.get('net_pnl_sum_components_usd', 0)
        warnings = analysis_result.get('warnings', '')
        time_period = analysis_result.get('time_period', '30d')
        
        # Format values exactly as main bot does
        embed_color = self.get_embed_color(score)
        median_hold_str = self.format_discord_time(median_hold_time_mins)
        median_mcap_str = f"${median_market_cap:,.0f}" if median_market_cap > 0 else "N/A"
        overall_roi_str = f"{overall_roi:.2f}%" if overall_roi != float('inf') else "Inf"
        
        # Create embed - exact structure from main bot
        embed = {
            "title": wallet_addr,
            "url": f"https://gmgn.ai/sol/address/{wallet_addr}",
            "color": embed_color,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "fields": [
                {
                    "name": "🏆 Copy Score",
                    "value": f"**{score}/100**",
                    "inline": True
                },
                {
                    "name": "🎯 Winrate",
                    "value": f"{winrate:.2f}%" if total_tokens_traded > 0 else "N/A",
                    "inline": True
                },
                {
                    "name": "📈 ROI",
                    "value": overall_roi_str,
                    "inline": True
                },
                {
                    "name": "💸 Median ROI",
                    "value": f"{median_trade_roi:.2f}%" if total_tokens_traded > 0 else "N/A",
                    "inline": True
                },
                {
                    "name": "📊 Avg ROI",
                    "value": f"{avg_trade_roi:.2f}%" if total_tokens_traded > 0 else "N/A",
                    "inline": True
                },
                {
                    "name": "⏱️ Hold Time",
                    "value": median_hold_str,
                    "inline": True
                },
                {
                    "name": "🔄 Positions",
                    "value": str(total_tokens_traded),
                    "inline": True
                },
                {
                    "name": "🕒 Last Active",
                    "value": str(last_trade),
                    "inline": True
                },
                {
                    "name": "📊 Entry MCAP",
                    "value": median_mcap_str,
                    "inline": True
                },
                {
                    "name": "💰 Realized P/L",
                    "value": f"${total_realized_pnl_usd:,.2f}",
                    "inline": True
                },
                {
                    "name": "💼 Unrealized P/L",
                    "value": f"${total_unrealized_pnl_usd:,.2f} ({num_open_positions} open)",
                    "inline": True
                },
                {
                    "name": "🏦 Net P/L",
                    "value": f"**${net_pnl_sum_components_usd:,.2f}**",
                    "inline": True
                },
                {
                    "name": "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
                    "value": "_ _",
                    "inline": False
                }
            ],
            "footer": {
                "text": f"Analysis for {short_wallet_addr} | {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
            }
        }
        
        # Add warnings if any (exact format from main bot)
        if warnings and warnings.lower() not in ["none", ""]:
            embed["fields"].append({
                "name": "⚠️ Warnings",
                "value": warnings[:1020],  # Discord field limit
                "inline": False
            })
        
        # Add developer credit and period (exact format from main bot)
        embed["fields"].extend([
            {
                "name": "👨‍💻 Developer",
                "value": "[@Mr_J_dev](https://x.com/Mr_J_dev)",
                "inline": True
            },
            {
                "name": "📅 Period",
                "value": time_period,
                "inline": True
            }
        ])
        
        return embed
    
    async def send_analysis_to_webhook(self, webhook_url: str, analysis_result: Dict[str, Any], 
                                     chart_data: Optional[bytes] = None,
                                     excel_path: Optional[str] = None) -> bool:
        """Send analysis result to Discord webhook"""
        try:
            # Create the embed
            embed = self.create_analysis_embed(analysis_result)
            
            # Prepare the webhook payload
            payload = {
                "username": "WHAD Analytics",
                "embeds": [embed]
            }
            
            # If we have chart data or excel, we need to send it as a file attachment
            if chart_data or excel_path:
                files_list = []
                if chart_data:
                    files_list.append(('file', ('pnl_chart.png', chart_data, 'image/png')))
                    embed["image"] = {"url": "attachment://pnl_chart.png"}
                if excel_path and os.path.exists(excel_path):
                    excel_filename = os.path.basename(excel_path)
                    files_list.append(('file', (excel_filename, open(excel_path, 'rb'), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')))
                response = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: requests.post(
                        webhook_url,
                        data={'payload_json': json.dumps(payload)},
                        files=files_list
                    )
                )
            else:
                # Send without file attachment
                response = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: requests.post(webhook_url, json=payload)
                )
            
            if response.status_code in {200,204}:
                log_info(f"Successfully sent analysis to Discord webhook")
                return True
            else:
                log_error(f"Discord webhook failed with status {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            log_error(f"Error sending to Discord webhook: {e}")
            return False
    
    async def send_test_message(self, webhook_url: str, username: str) -> bool:
        """Send a test message to verify webhook functionality"""
        try:
            payload = {
                "username": "WHAD Analytics",
                "content": f"🧪 **WHAD Test Message for {username}**\n\nYour Discord webhook is working correctly! You'll receive wallet analysis results here.",
            }
            
            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: requests.post(webhook_url, json=payload)
            )
            
            if response.status_code == 204:
                log_info(f"Test message sent successfully to webhook")
                return True
            else:
                log_error(f"Test message failed with status {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            log_error(f"Error sending test message to webhook: {e}")
            return False


# Global instance
discord_webhook_service = DiscordWebhookService() 