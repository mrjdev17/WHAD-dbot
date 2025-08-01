document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('multi-wallet-form');
    const walletListEl = document.getElementById('wallet_list');
    const walletFileEl = document.getElementById('wallet_file');
    const timePeriodEl = document.getElementById('time_period');
    const resultSection = document.getElementById('multi-results');
    const summaryDiv = document.getElementById('batchSummary');
    const downloadBtn = document.getElementById('downloadExcelBtn');

    // File upload display update
    walletFileEl.addEventListener('change', (e) => {
        const fileText = document.querySelector('.file-text');
        const fileIcon = document.querySelector('.file-upload-display i');
        
        if (e.target.files.length > 0) {
            const fileName = e.target.files[0].name;
            fileText.textContent = fileName;
            fileIcon.className = 'fas fa-file-check';
            fileText.style.color = 'var(--success-color)';
        } else {
            fileText.textContent = 'Choose .txt file';
            fileIcon.className = 'fas fa-cloud-upload-alt';
            fileText.style.color = 'var(--text-secondary)';
        }
    });

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const addresses = await collectAddresses();
        if (!addresses.length) {
            alert('Please provide at least one wallet address');
            return;
        }
        const mode = document.querySelector('input[name="mode"]:checked').value;
        const body = {
            wallet_addresses: addresses,
            time_period: timePeriodEl.value,
            mode: mode
        };
        try {
            summaryDiv.innerHTML = '<p>⏳ Processing...</p>';
            resultSection.style.display = 'block';
            const resp = await fetch('/api/v2/multi_wallet', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body)
            });
            if (!resp.ok) {
                const err = await resp.json().catch(() => ({}));
                throw new Error(err.error || 'Request failed');
            }
            const data = await resp.json();
            renderSummary(data);
        } catch (err) {
            summaryDiv.innerHTML = `<p class="text-danger">❌ ${err.message}</p>`;
            downloadBtn.style.display = 'none';
        }
    });

    async function collectAddresses() {
        const txt = walletListEl.value.trim();
        const list = [];
        if (txt) {
            txt.split(/[,\n]/).forEach((a) => {
                const addr = a.trim();
                if (addr) list.push(addr);
            });
        }
        if (walletFileEl.files.length) {
            const fileText = await walletFileEl.files[0].text();
            fileText.split(/[,\n]/).forEach((a) => {
                const addr = a.trim();
                if (addr && !list.includes(addr)) list.push(addr);
            });
        }
        return list;
    }

    function renderSummary(resp) {
        const { successful, failed, results, excel_filename, mode } = resp;
        
        // Summary stats with new styling
        let html = `
            <div class="batch-summary-stats">
                <div class="summary-stat success">
                    <i class="fas fa-check-circle"></i>
                    <span>${successful} successful</span>
                </div>
                <div class="summary-stat error">
                    <i class="fas fa-times-circle"></i>
                    <span>${failed} failed</span>
                </div>
                <div class="summary-stat info">
                    <i class="fas fa-layer-group"></i>
                    <span>${mode === 'advanced' ? 'Advanced Analysis' : 'Simple Analysis'}</span>
                </div>
            </div>
        `;
        
        if (results && results.length) {
            // Check if this is advanced mode for enhanced display
            if (mode === 'advanced') {
                html += renderAdvancedResults(results);
            } else {
                html += renderSimpleResults(results);
            }
        }
        
        summaryDiv.innerHTML = html;
        if (excel_filename) {
            downloadBtn.href = `/download/${excel_filename}`;
            downloadBtn.style.display = 'inline-flex';
        } else {
            downloadBtn.style.display = 'none';
        }
    }

    function renderAdvancedResults(results) {
        let html = '<div class="advanced-results-container">';
        
        results.forEach((r, index) => {
            if (r.success) {
                html += generateAdvancedWalletCard(r, index);
            } else {
                html += generateFailedWalletCard(r, index);
            }
        });
        
        html += '</div>';
        return html;
    }

    function renderSimpleResults(results) {
        let html = `
            <div class="results-table-container">
                <table class="history-table">
                  <thead>
                    <tr>
                        <th>WALLET ADDRESS</th>
                        <th>PERIOD</th>
                        <th>ROI</th>
                        <th>WIN RATE</th>
                        <th>COPY SCORE</th>
                        <th>TRADES</th>
                        <th>MEDIAN ROI</th>
                        <th>AVG ROI</th>
                        <th>HOLD TIME (MIN)</th>
                        <th>ENTRY MCAP</th>
                        <th>ACTIONS</th>
                    </tr>
                  </thead>
                  <tbody>`;
        
        results.forEach(r => {
            if (r.success) {
                const roi = parseFloat(r.roi) || 0;
                const winRateRaw = parseFloat(r.win_rate) || 0;
                const medianRoi = parseFloat(r.median_roi) || 0;
                const avgRoi = parseFloat(r.avg_roi) || 0;
                const holdTime = parseFloat(r.median_hold_time) || 0;
                const entryMcap = parseFloat(r.entry_mcap) || 0;
                const winningTrades = parseInt(r.winning_trades || 0);
                const losingTrades = parseInt(r.losing_trades || 0);
                
                const displayRoi = roi !== 0 ? roi : medianRoi;
                
                let winRate = winRateRaw;
                const tradeCountForRate = winningTrades + losingTrades;
                if ((isNaN(winRate) || winRate === 0) && tradeCountForRate > 0) {
                    winRate = (winningTrades / tradeCountForRate) * 100;
                }
                if (isNaN(winRate)) winRate = 0;
                
                const copyScore = parseFloat(r.copy_score);
                
                html += `
                <tr>
                    <td>
                        <div class="wallet-info">
                            <div class="wallet-address">${r.wallet_address.slice(0, 6)}...${r.wallet_address.slice(-4)}</div>
                            <div class="scan-time">just now</div>
                        </div>
                    </td>
                    <td>
                        <span class="period-badge">${r.time_period}</span>
                    </td>
                    <td>
                        <span class="stat-value ${displayRoi > 0 ? 'stat-positive' : displayRoi < 0 ? 'stat-negative' : 'stat-neutral'}">
                            ${displayRoi > 0 ? '+' : ''}${displayRoi.toFixed(1)}%
                        </span>
                    </td>
                    <td>
                        <span class="stat-value ${winRate >= 50 ? 'stat-positive' : 'stat-negative'}">
                            ${winRate.toFixed(1)}%
                        </span>
                    </td>
                    <td>
                        <span class="stat-value stat-neutral">
                            ${(!isNaN(copyScore) && copyScore > 0) ? copyScore.toFixed(0) : 'N/A'}
                        </span>
                    </td>
                    <td>
                        <span class="stat-value stat-neutral">
                            ${r.total_trades || 0}
                        </span>
                    </td>
                    <td>
                        <span class="stat-value ${medianRoi > 0 ? 'stat-positive' : medianRoi < 0 ? 'stat-negative' : 'stat-neutral'}">
                            ${medianRoi > 0 ? '+' : ''}${medianRoi.toFixed(1)}%
                        </span>
                    </td>
                    <td>
                        <span class="stat-value ${avgRoi > 0 ? 'stat-positive' : avgRoi < 0 ? 'stat-negative' : 'stat-neutral'}">
                            ${avgRoi > 0 ? '+' : ''}${avgRoi.toFixed(1)}%
                        </span>
                    </td>
                    <td>
                        <span class="stat-value stat-neutral">
                            ${holdTime > 0 ? holdTime.toFixed(0) + ' min' : 'N/A'}
                        </span>
                    </td>
                    <td>
                        <span class="stat-value stat-neutral">
                            ${entryMcap > 0 ? formatNumber(entryMcap) : 'N/A'}
                        </span>
                    </td>
                    <td>
                        <div class="action-buttons">
                            <button class="action-btn btn-analyze" onclick="reAnalyze('${r.wallet_address}', '${r.time_period}')" title="Re-analyze">
                                <i class="fas fa-microscope"></i>
                            </button>
                            <button class="action-btn btn-watchlist" onclick="addToWatchlist('${r.wallet_address}')" title="Add to Watchlist">
                                <i class="fas fa-star"></i>
                            </button>
                        </div>
                    </td>
                </tr>
            `;
            } else {
                html += `<tr class="error-row">
                    <td>
                        <div class="wallet-info">
                           <div class="wallet-address">${r.wallet_address.slice(0, 6)}...${r.wallet_address.slice(-4)}</div>
                           <div class="scan-time">failed</div>
                        </div>
                    </td>
                    <td colspan="9" class="error-message">❌ ${r.error_message || 'Analysis failed'}</td>
                    <td>
                      <div class="action-buttons">
                         <button class="action-btn btn-analyze" onclick="reAnalyze('${r.wallet_address}', 'MAX')" title="Retry"><i class="fas fa-redo"></i></button>
                      </div>
                    </td>
                </tr>`;
            }
        });
        
        html += '</tbody></table></div>';
        return html;
    }

    function generateAdvancedWalletCard(walletData, index) {
        const roi = parseFloat(walletData.roi) || 0;
        const winRateRaw = parseFloat(walletData.win_rate) || 0;
        const medianRoi = parseFloat(walletData.median_roi) || 0;
        const avgRoi = parseFloat(walletData.avg_roi) || 0;
        const holdTime = parseFloat(walletData.median_hold_time) || 0;
        const entryMcap = parseFloat(walletData.entry_mcap) || 0;
        const winningTrades = parseInt(walletData.winning_trades || 0);
        const losingTrades = parseInt(walletData.losing_trades || 0);
        const copyScore = parseFloat(walletData.copy_score) || 0;
        const totalTrades = walletData.total_trades || 0;
        
        const displayRoi = roi !== 0 ? roi : medianRoi;
        let winRate = winRateRaw;
        const tradeCountForRate = winningTrades + losingTrades;
        if ((isNaN(winRate) || winRate === 0) && tradeCountForRate > 0) {
            winRate = (winningTrades / tradeCountForRate) * 100;
        }
        if (isNaN(winRate)) winRate = 0;

        // Get trader profile and classification
        const traderProfile = walletData.profile_label || 'Unknown Trader';
        const profileClass = getProfileClass(traderProfile);
        
        // TP Recommendations (if available) - moved to details section
        const tpRecommendations = walletData.tp_recommendations || null;
        
        return `
            <div class="advanced-wallet-card" data-wallet="${walletData.wallet_address}">
                <div class="wallet-card-header">
                    <div class="wallet-identity">
                        <div class="wallet-address-full">
                            <i class="fas fa-wallet"></i>
                            <span class="address-text">${walletData.wallet_address}</span>
                            <button class="copy-address-btn" onclick="copyToClipboard('${walletData.wallet_address}')" title="Copy Address">
                                <i class="fas fa-copy"></i>
                            </button>
                        </div>
                        <div class="trader-profile-badge ${profileClass}">
                            <i class="fas fa-user-tag"></i>
                            ${traderProfile}
                        </div>
                    </div>
                    <div class="wallet-actions">
                        <button class="action-btn btn-analyze" onclick="reAnalyze('${walletData.wallet_address}', '${walletData.time_period}')" title="Re-analyze">
                            <i class="fas fa-microscope"></i>
                            <span>Re-analyze</span>
                        </button>
                        <button class="action-btn btn-watchlist" onclick="addToWatchlist('${walletData.wallet_address}')" title="Add to Watchlist">
                            <i class="fas fa-star"></i>
                            <span>Watchlist</span>
                        </button>
                        <button class="action-btn btn-expand" onclick="toggleWalletDetails('${walletData.wallet_address}')" title="Toggle Details">
                            <i class="fas fa-chevron-down"></i>
                            <span>Details</span>
                        </button>
                    </div>
                </div>

                <div class="wallet-metrics-grid">
                    <div class="metric-item primary">
                        <div class="metric-icon">
                            <i class="fas fa-chart-line"></i>
                        </div>
                        <div class="metric-content">
                            <div class="metric-label">Overall ROI</div>
                            <div class="metric-value ${displayRoi > 0 ? 'positive' : displayRoi < 0 ? 'negative' : 'neutral'}">
                                ${displayRoi > 0 ? '+' : ''}${displayRoi.toFixed(1)}%
                            </div>
                        </div>
                    </div>

                    <div class="metric-item">
                        <div class="metric-icon">
                            <i class="fas fa-target"></i>
                        </div>
                        <div class="metric-content">
                            <div class="metric-label">Win Rate</div>
                            <div class="metric-value ${winRate >= 50 ? 'positive' : 'negative'}">
                                ${winRate.toFixed(1)}%
                            </div>
                        </div>
                    </div>

                    <div class="metric-item">
                        <div class="metric-icon">
                            <i class="fas fa-trophy"></i>
                        </div>
                        <div class="metric-content">
                            <div class="metric-label">Copy Score</div>
                            <div class="metric-value ${copyScore >= 70 ? 'positive' : copyScore >= 40 ? 'neutral' : 'negative'}">
                                ${copyScore > 0 ? copyScore.toFixed(0) : 'N/A'}
                            </div>
                        </div>
                    </div>

                    <div class="metric-item">
                        <div class="metric-icon">
                            <i class="fas fa-exchange-alt"></i>
                        </div>
                        <div class="metric-content">
                            <div class="metric-label">Total Trades</div>
                            <div class="metric-value neutral">
                                ${totalTrades}
                            </div>
                        </div>
                    </div>

                    <div class="metric-item">
                        <div class="metric-icon">
                            <i class="fas fa-clock"></i>
                        </div>
                        <div class="metric-content">
                            <div class="metric-label">Avg Hold Time</div>
                            <div class="metric-value neutral">
                                ${holdTime > 0 ? formatHoldTime(holdTime) : 'N/A'}
                            </div>
                        </div>
                    </div>

                    <div class="metric-item">
                        <div class="metric-icon">
                            <i class="fas fa-coins"></i>
                        </div>
                        <div class="metric-content">
                            <div class="metric-label">Entry MCap</div>
                            <div class="metric-value neutral">
                                ${entryMcap > 0 ? formatNumber(entryMcap) : 'N/A'}
                            </div>
                        </div>
                    </div>
                </div>

                <div class="wallet-details-section" id="details-${walletData.wallet_address}">
                    <div class="details-grid">
                        <div class="detail-item">
                            <span class="detail-label">Median ROI:</span>
                            <span class="detail-value ${medianRoi > 0 ? 'positive' : medianRoi < 0 ? 'negative' : 'neutral'}">
                                ${medianRoi > 0 ? '+' : ''}${medianRoi.toFixed(1)}%
                            </span>
                        </div>
                        <div class="detail-item">
                            <span class="detail-label">Average ROI:</span>
                            <span class="detail-value ${avgRoi > 0 ? 'positive' : avgRoi < 0 ? 'negative' : 'neutral'}">
                                ${avgRoi > 0 ? '+' : ''}${avgRoi.toFixed(1)}%
                            </span>
                        </div>
                        <div class="detail-item">
                            <span class="detail-label">Winning Trades:</span>
                            <span class="detail-value positive">${winningTrades}</span>
                        </div>
                        <div class="detail-item">
                            <span class="detail-label">Losing Trades:</span>
                            <span class="detail-value negative">${losingTrades}</span>
                        </div>
                        <div class="detail-item">
                            <span class="detail-label">Analysis Period:</span>
                            <span class="detail-value neutral">
                                <span class="period-badge">${walletData.time_period}</span>
                            </span>
                        </div>
                        <div class="detail-item">
                            <span class="detail-label">Analyzed:</span>
                            <span class="detail-value neutral">Just now</span>
                        </div>
                    </div>
                    
                    ${tpRecommendations ? generateTPRecommendationsSection(tpRecommendations, walletData.wallet_address) : ''}
                </div>
            </div>
        `;
    }

    function generateFailedWalletCard(walletData, index) {
        return `
            <div class="advanced-wallet-card failed">
                <div class="wallet-card-header">
                    <div class="wallet-identity">
                        <div class="wallet-address-full">
                            <i class="fas fa-wallet"></i>
                            <span class="address-text">${walletData.wallet_address}</span>
                            <button class="copy-address-btn" onclick="copyToClipboard('${walletData.wallet_address}')" title="Copy Address">
                                <i class="fas fa-copy"></i>
                            </button>
                        </div>
                        <div class="trader-profile-badge failed">
                            <i class="fas fa-exclamation-triangle"></i>
                            Analysis Failed
                        </div>
                    </div>
                    <div class="wallet-actions">
                        <button class="action-btn btn-analyze" onclick="reAnalyze('${walletData.wallet_address}', 'MAX')" title="Retry Analysis">
                            <i class="fas fa-redo"></i>
                            <span>Retry</span>
                        </button>
                    </div>
                </div>
                <div class="error-details">
                    <div class="error-icon">
                        <i class="fas fa-times-circle"></i>
                    </div>
                    <div class="error-message">
                        <strong>Error:</strong> ${walletData.error_message || 'Analysis failed for unknown reason'}
                    </div>
                </div>
            </div>
        `;
    }

    // Format number exactly like history page
    function formatNumber(num) {
        if (!num || num === 0) return 'N/A';
        if (num >= 1e9) return '$' + (num / 1e9).toFixed(1) + 'B';
        if (num >= 1e6) return '$' + (num / 1e6).toFixed(1) + 'M';
        if (num >= 1e3) return '$' + (num / 1e3).toFixed(1) + 'K';
        return '$' + num.toFixed(2);
    }

    // Re-analyze redirects to main dashboard with wallet param
    window.reAnalyze = function(walletAddr, period){
        const url = new URL('/', window.location.origin);
        url.searchParams.set('wallet', walletAddr);
        url.searchParams.set('period', period);
        window.location.href = url.toString();
    };

    window.addToWatchlist = function(walletAddr){
        alert('Add '+walletAddr+' to watchlist (feature coming soon)');
    };

    // Helper functions for advanced mode
    function getProfileClass(profile) {
        const profileLower = profile.toLowerCase();
        if (profileLower.includes('excellent') || profileLower.includes('elite')) return 'excellent';
        if (profileLower.includes('good') || profileLower.includes('strong')) return 'good';
        if (profileLower.includes('average') || profileLower.includes('moderate')) return 'average';
        if (profileLower.includes('poor') || profileLower.includes('weak')) return 'poor';
        if (profileLower.includes('inactive')) return 'inactive';
        return 'neutral';
    }

    function formatHoldTime(minutes) {
        if (!minutes || minutes === 'N/A') return 'N/A';
        if (minutes < 60) return `${Math.round(minutes)}m`;
        if (minutes < 1440) return `${Math.round(minutes / 60)}h`;
        return `${Math.round(minutes / 1440)}d`;
    }

    function generateTPRecommendationsSection(tpData, walletAddress) {
        if (!tpData || (!tpData.dynamic && !tpData.conservative)) {
            return '';
        }

        const formatPercent = (num) => {
            if (num === null || num === undefined || num === 'N/A') return 'N/A';
            if (typeof num === 'string') return num;
            return num.toFixed(1) + '%';
        };

        const traderProfile = tpData.trader_profile || 'Unknown';
        const avgMissed = tpData.raw_avg_missed_profit || tpData.avg_missed_profit || 0;
        const medianMissed = tpData.median_missed_profit || 0;

        return `
            <div class="tp-recommendations-section">
                <div class="tp-header">
                    <h4><i class="fas fa-bullseye"></i> Take Profit Recommendations</h4>
                    <div class="trader-insights">
                        <div class="insight-item">
                            <span class="insight-label">Trader Profile:</span>
                            <span class="insight-value">${traderProfile}</span>
                        </div>
                        <div class="insight-item">
                            <span class="insight-label">Avg Missed Profit:</span>
                            <span class="insight-value">${formatPercent(avgMissed)}</span>
                        </div>
                        <div class="insight-item">
                            <span class="insight-label">Median Missed:</span>
                            <span class="insight-value">${formatPercent(medianMissed)}</span>
                        </div>
                    </div>
                </div>

                <div class="tp-strategies">
                    ${tpData.dynamic ? generateTPStrategy(tpData.dynamic, 'Dynamic (Aggressive)', 'dynamic') : ''}
                    ${tpData.conservative ? generateTPStrategy(tpData.conservative, 'Conservative (Secure)', 'conservative') : ''}
                </div>
            </div>
        `;
    }

    function generateTPStrategy(strategy, title, type) {
        const tps = strategy.formatted_tps || [];
        const sellPercentages = strategy.sell_percentages || [];
        const moonbag = strategy.moonbag_percent || 0;

        let tpItems = '';
        for (let i = 0; i < Math.min(tps.length, 6); i++) {
            const tpValue = tps[i] || 'N/A';
            const sellPercent = sellPercentages[i] || 0;
            tpItems += `
                <div class="tp-item ${type}">
                    <div class="tp-number">TP${i + 1}</div>
                    <div class="tp-price">${tpValue}</div>
                    <div class="tp-percentage">${sellPercent}%</div>
                </div>
            `;
        }

        return `
            <div class="tp-strategy ${type}">
                <div class="strategy-header">
                    <h5>${title}</h5>
                    <div class="moonbag-info">
                        <i class="fas fa-moon"></i>
                        <span>Moonbag: ${moonbag.toFixed(1)}%</span>
                    </div>
                </div>
                <div class="tp-grid">
                    ${tpItems}
                </div>
            </div>
        `;
    }

    // Interaction handlers for advanced mode
    window.toggleWalletDetails = function(walletAddress) {
        const detailsSection = document.getElementById(`details-${walletAddress}`);
        const expandBtn = document.querySelector(`[data-wallet=\"${walletAddress}\"] .btn-expand`);

        const isOpen = detailsSection.classList.contains('open');
        if (!isOpen) {
            detailsSection.classList.add('open');
            expandBtn.classList.add('open');
            expandBtn.querySelector('i').className = 'fas fa-chevron-up';
            expandBtn.querySelector('span').textContent = 'Hide';
        } else {
            detailsSection.classList.remove('open');
            expandBtn.classList.remove('open');
            expandBtn.querySelector('i').className = 'fas fa-chevron-down';
            expandBtn.querySelector('span').textContent = 'Details';
        }
    };

    // Use the global copyToClipboard function from utils.js
    window.copyToClipboard = copyToClipboard;
}); 