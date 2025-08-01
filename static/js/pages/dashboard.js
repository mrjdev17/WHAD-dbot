/**
 * WHAD Analytics - Dashboard Page
 * Handles wallet analysis functionality and dashboard interactions
 */

class DashboardManager {
    constructor() {
        this.currentAnalysis = null;
        this.selectedStrategy = null;
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.loadQuickStats();
        this.setupFormValidation();
    }

    setupEventListeners() {
        const form = $('#wallet-form');
        const addToWatchlistBtn = $('#add-to-watchlist-btn');
        const addToDbotBtn = $('#add-to-dbot-btn');

        if (form) {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                this.analyzeWallet();
            });
        }

        if (addToWatchlistBtn) {
            addToWatchlistBtn.addEventListener('click', () => {
                this.addToWatchlist();
            });
        }

        if (addToDbotBtn) {
            addToDbotBtn.addEventListener('click', async () => {
                await this.openDbotStrategyModal();
            });
        }

        // Strategy selection
        document.addEventListener('click', (e) => {
            if (e.target.closest('.strategy-option')) {
                this.selectStrategy(e.target.closest('.strategy-option'));
            }
        });

        // Confirm DBot strategy
        const confirmBtn = $('#confirm-dbot-strategy');
        if (confirmBtn) {
            confirmBtn.addEventListener('click', () => {
                this.createDbotTask();
            });
        }
    }

    setupFormValidation() {
        const walletInput = $('#wallet_address');
        if (walletInput) {
            walletInput.addEventListener('input', (e) => {
                const isValid = this.validateWalletAddress(e.target.value);
                if (isValid) {
                    e.target.classList.remove('error');
                    e.target.classList.add('valid');
                } else {
                    e.target.classList.remove('valid');
                    e.target.classList.add('error');
                }
            });
        }
    }

    validateWalletAddress(address) {
        // Basic Solana address validation
        if (!address) return false;
        
        // Remove whitespace
        address = address.trim();
        
        // Check length (32-44 characters for Solana)
        if (address.length < 32 || address.length > 44) return false;
        
        // Check if it's base58 (alphanumeric, no 0, O, I, l)
        const base58Regex = /^[1-9A-HJ-NP-Za-km-z]+$/;
        return base58Regex.test(address);
    }

    async loadQuickStats() {
        try {
            const result = await getData('/get_user_stats');
            if (result.success) {
                const stats = result.data;
                this.updateQuickStats(stats);
            }
        } catch (error) {
            console.error('Failed to load quick stats:', error);
        }
    }

    updateQuickStats(stats) {
        const metricValues = $$('.metric-value');
        if (metricValues.length >= 4) {
            this.animateValue(metricValues[0], 0, stats.totalScans);
            this.animateValue(metricValues[1], 0, stats.averageScore);
            this.animateValue(metricValues[2], 0, stats.watchlistItems);
            this.animateValue(metricValues[3], 0, stats.successRate);
        }
    }

    animateValue(element, start, end) {
        const duration = 1000;
        const startTime = performance.now();
        
        const animate = (currentTime) => {
            const elapsed = currentTime - startTime;
            const progress = Math.min(elapsed / duration, 1);
            
            const current = Math.round(start + (end - start) * progress);
            element.textContent = element.textContent.includes('%') ? `${current}%` : current;
            
            if (progress < 1) {
                requestAnimationFrame(animate);
            }
        };
        
        requestAnimationFrame(animate);
    }

    async analyzeWallet() {
        const walletAddress = $('#wallet_address').value.trim();
        const timePeriod = $('#time_period').value;

        if (!this.validateWalletAddress(walletAddress)) {
            notifications.error('Please enter a valid Solana wallet address');
            return;
        }

        this.showAnalysisLoading();

        try {
            const response = await postData('/analyze', {
                wallet_address: walletAddress,
                time_period: timePeriod
            });

            if (response.error) {
                throw new Error(response.error);
            }

            this.currentAnalysis = response;
            this.displayResults(response);
            notifications.success('Wallet analysis completed successfully!');

        } catch (error) {
            this.hideResults();
            console.error('Analysis error:', error);
            notifications.error(`Analysis failed: ${error.message}`);
        }
    }

    showAnalysisLoading() {
        const resultsSection = $('#results-section');
        const resultsContent = $('#results-content');
        const addToWatchlistBtn = $('#add-to-watchlist-btn');
        const addToDbotBtn = $('#add-to-dbot-btn');

        resultsContent.innerHTML = `
            <div class="analysis-loading">
                <div class="loading-spinner-large"></div>
                <div class="loading-message">Analyzing wallet performance...</div>
                <div class="loading-submessage">This may take a few moments</div>
            </div>
        `;
        
        hide(addToWatchlistBtn);
        hide(addToDbotBtn);
        show(resultsSection);
    }

    displayResults(data) {
        const resultsContent = $('#results-content');
        const addToWatchlistBtn = $('#add-to-watchlist-btn');
        const addToDbotBtn = $('#add-to-dbot-btn');
        
        // Determine score class
        const scoreClass = this.getScoreClass(data.score);
        
        // Extract GMGN data
        const gmgnData = data.gmgn_data || {};
        const solBalance = gmgnData.sol_balance || 0;
        const tags = gmgnData.tags || [];
        
        // ===== BADGES IN CARD HEADER (SOL BAL + TAGS) =====
        this._updateHeaderBadges(solBalance, tags);
        
        // Create tags HTML
        const tagsHtml = tags.length > 0 ? 
            `<div class="wallet-tags">
                <span class="tags-label">Bot Tags:</span>
                ${tags.map(tag => `<span class="bot-tag">${tag}</span>`).join('')}
            </div>` : '';
        
        resultsContent.innerHTML = `
            <div class="wallet-header">
                <div class="wallet-info">
                    <h3>Wallet Analysis Results</h3>
                    ${tagsHtml}
                </div>
                <div class="sol-balance">
                    <div class="sol-balance-value">
                        ${solBalance.toFixed(2)} SOL
                    </div>
                    <div class="sol-balance-label">Current Balance</div>
                </div>
            </div>

            <div class="results-grid">
                <div class="result-metric">
                    <div class="result-metric-value ${data.pnl >= 0 ? 'positive' : 'negative'}">
                        ${formatCurrency(data.pnl)}
                    </div>
                    <div class="result-metric-label">Total P&L</div>
                </div>
                <div class="result-metric">
                    <div class="result-metric-value ${data.roi >= 0 ? 'positive' : 'negative'}">
                        ${formatPercentage(data.roi)}
                    </div>
                    <div class="result-metric-label">ROI</div>
                </div>
                <div class="result-metric">
                    <div class="result-metric-value neutral">
                        ${data.total_trades || 0}
                    </div>
                    <div class="result-metric-label">Total Trades</div>
                </div>
                <div class="result-metric">
                    <div class="result-metric-value ${data.win_rate >= 50 ? 'positive' : 'negative'}">
                        ${formatPercentage(data.win_rate)}
                    </div>
                    <div class="result-metric-label">Win Rate</div>
                </div>
            </div>

            <div class="wallet-score">
                <div class="score-circle ${scoreClass}">
                    ${Math.round(data.score || 0)}
                </div>
            </div>

            <div class="additional-metrics">
                <h3>Additional Metrics</h3>
                <div class="results-grid">
                    <div class="result-metric">
                        <div class="result-metric-value neutral">
                            ${formatPercentage(data.median_roi)}
                        </div>
                        <div class="result-metric-label">Median ROI</div>
                    </div>
                    <div class="result-metric">
                        <div class="result-metric-value neutral">
                            ${data.median_hold_time ? `${Math.round(data.median_hold_time)}h` : 'N/A'}
                        </div>
                        <div class="result-metric-label">Avg Hold Time</div>
                    </div>
                    <div class="result-metric">
                        <div class="result-metric-value neutral">
                            ${formatCurrency(data.entry_mcap)}
                        </div>
                        <div class="result-metric-label">Avg Entry MCap</div>
                    </div>
                    <div class="result-metric">
                        <div class="result-metric-value ${data.wins >= data.losses ? 'positive' : 'negative'}">
                            ${data.wins}/${data.losses}
                        </div>
                        <div class="result-metric-label">Wins/Losses</div>
                    </div>
                </div>
            </div>

            ${data.excel_url ? `
                <div class="export-section">
                    <a href="${data.excel_url}" class="btn btn-success" download>
                        <i class="fas fa-download"></i>
                        Download Excel Report
                    </a>
                </div>
            ` : ''}
        `;
        
        // Show both buttons
        show(addToWatchlistBtn);
        show(addToDbotBtn);
    }

    async openDbotStrategyModal() {
        console.log('Opening DBot strategy modal...');
        
        if (!this.currentAnalysis) {
            notifications.warning('No analysis data available');
            return;
        }

        const modal = $('#dbotStrategyModal');
        if (!modal) {
            console.error('DBot strategy modal not found in DOM');
            return;
        }
        
        // Populate wallet summary
        $('#modal-wallet-address').textContent = formatWalletAddress(this.currentAnalysis.wallet_address);
        $('#modal-wallet-score').textContent = Math.round(this.currentAnalysis.score || 0);
        $('#modal-win-rate').textContent = formatPercentage(this.currentAnalysis.win_rate);
        $('#modal-roi').textContent = formatPercentage(this.currentAnalysis.roi);
        
        // Reset selection
        this.selectedStrategy = null;
        document.querySelectorAll('.strategy-option').forEach(option => {
            option.classList.remove('selected');
        });
        $('#confirm-dbot-strategy').disabled = true;
        
        // Load groups from DBot API
        console.log('Loading DBot groups...');
        await this.loadDbotGroups();
        
        console.log('Showing modal...');
        show(modal);
    }

    async loadDbotGroups() {
        const groupSelect = $('#dbot-group-select');
        
        if (!groupSelect) {
            console.error('Group select element not found in DOM');
            return;
        }
        
        console.log('Group select element found:', groupSelect);
        
        try {
            // Show loading state
            groupSelect.innerHTML = '<option value="">Loading groups...</option>';
            
            // Fetch groups from API
            console.log('Fetching groups from /api/dbot/groups...');
            const response = await getData('/api/dbot/groups');
            console.log('Groups API response:', response);
            
            if (response.success && response.groups) {
                // Clear loading option
                groupSelect.innerHTML = '';
                
                // Add default option
                const defaultOption = document.createElement('option');
                defaultOption.value = '';
                defaultOption.textContent = 'No Group (Default)';
                groupSelect.appendChild(defaultOption);
                
                // Add group options
                response.groups.forEach(group => {
                    const option = document.createElement('option');
                    option.value = group.id;
                    option.textContent = group.name;
                    groupSelect.appendChild(option);
                    console.log(`Added group: ${group.name} (ID: ${group.id})`);
                });
                
                console.log(`Successfully loaded ${response.groups.length} groups`);
            } else {
                // Show error state
                groupSelect.innerHTML = '<option value="">Failed to load groups</option>';
                console.error('Failed to load groups:', response.error || 'Unknown error');
            }
        } catch (error) {
            console.error('Error fetching groups:', error);
            groupSelect.innerHTML = '<option value="">Error loading groups</option>';
        }
    }

    selectStrategy(optionElement) {
        const strategy = optionElement.dataset.strategy;
        
        // Remove previous selection
        document.querySelectorAll('.strategy-option').forEach(option => {
            option.classList.remove('selected');
        });
        
        // Add selection to clicked option
        optionElement.classList.add('selected');
        this.selectedStrategy = strategy;
        
        // Enable confirm button
        $('#confirm-dbot-strategy').disabled = false;
    }

    async createDbotTask() {
        if (!this.currentAnalysis || !this.selectedStrategy) {
            notifications.warning('Please select a strategy');
            return;
        }

        try {
            // Check if API key and wallet ID are configured
            const configResponse = await getData('/api/dbot/config');
            if (!configResponse.api_key_set) {
                notifications.error('DBot API key not configured. Please go to DBot Settings and add your API key first.');
                if (confirm('Would you like to go to DBot Settings now?')) {
                    window.location.href = '/dbot-settings';
                }
                return;
            }
            
            if (!configResponse.wallet_id) {
                notifications.error('DBot Wallet ID not configured. Please go to DBot Settings and add your Wallet ID first.');
                if (confirm('Would you like to go to DBot Settings now?')) {
                    window.location.href = '/dbot-settings';
                }
                return;
            }

            $('#confirm-dbot-strategy').disabled = true;
            $('#confirm-dbot-strategy').innerHTML = '<i class="fas fa-spinner fa-spin"></i> Creating...';

            // Get selected group ID
            const groupSelect = $('#dbot-group-select');
            const selectedGroupId = groupSelect.value || null;
            console.log('Selected group ID:', selectedGroupId);

            // Use the exact JSON structure with auto-generation
            const taskConfig = {
                enabled: false,
                name: "WILL_BE_AUTO_GENERATED",
                chain: "solana",
                dexFilter: [],
                targetIds: [this.currentAnalysis.wallet_address], // Auto-filled with analyzed wallet
                tokenBlacklist: [],
                walletId: "WILL_BE_AUTO_GENERATED",
                groupId: selectedGroupId,
                strategy: this.selectedStrategy,
                wallet_analysis: this.currentAnalysis,
                buySettings: {
                    enabled: true,
                    startHour: null,
                    endHour: null,
                    buyAmountType: "fixed_amount",
                    maxBuyAmountUI: 0.2,
                    buyRatio: 1,
                    maxBalanceUI: 100,
                    reservedAmountUI: 0.01,
                    targetMinAmountUI: 0.01,
                    targetMaxAmountUI: 0.5,
                    minTokenMCUSD: 6000,
                    maxTokenMCUSD: 1000000,
                    maxBuyTax: 0.1,
                    maxSellTax: 0.1,
                    customFeeAndTip: true,
                    priorityFee: 0.0003,
                    gasFeeDelta: 5,
                    maxFeePerGas: 100,
                    jitoEnabled: false,
                    jitoTip: 0.0003,
                    maxSlippage: 0.25,
                    skipFreezableToken: true,
                    skipMintableToken: true,
                    skipDelegatedToken: true,
                    skipNotOpensource: false,
                    skipHoneyPot: false,
                    skipTargetIncreasePosition: false,
                    minBurnedLp: 0,
                    minLpUsd: 10000000,
                    minTokenAgeMs: 10000000,
                    maxTokenAgeMs: 100000000,
                    maxTopHoldPercent: 0.5,
                    maxBuyTimesPerToken: 5,
                    maxBuyAmountPerToken: 0.1,
                    buyExist: true,
                    buyOncePerWallet: false,
                    concurrentNodes: 2,
                    retries: 2,
                    minLiquidity: 0,
                    minHolders: 0,
                    minSocialMediaCount: 0
                },
                sellSettings: {
                    enabled: true,
                    startHour: null,
                    endHour: null,
                    mode: "mixed",
                    sellAmountType: "follow_ratio",
                    xTargetRatio: 2,
                    sellSpeedType: "fast",
                    targetMinAmountUI: 0.1,
                    targetMaxAmountUI: 0.5,
                    stopEarnPercent: 1,
                    stopLossPercent: 0.5,
                    stopEarnGroup: [
                        // These will be auto-generated based on strategy and wallet analysis
                        {
                            pricePercent: 0.6,
                            amountPercent: 0.22
                        },
                        {
                            pricePercent: 0.88,
                            amountPercent: 0.25
                        },
                        {
                            pricePercent: 1.86,
                            amountPercent: 0.21
                        },
                        {
                            pricePercent: 4.01,
                            amountPercent: 0.18
                        }
                    ],
                    stopLossGroup: [],
                    trailingStopGroup: [],
                    pnlOrderExpireDelta: 86400000,
                    pnlOrderExpireExecute: false,
                    pnlOrderUseMidPrice: true,
                    sellMode: "smart",
                    migrateSellPercent: 0,
                    minDevSellPercent: 0.01,
                    devSellPercent: 1,
                    customFeeAndTip: true,
                    priorityFee: 0.0002,
                    gasFeeDelta: 5,
                    maxFeePerGas: 100,
                    jitoEnabled: false,
                    jitoTip: 0.0002,
                    maxSlippage: 0.25,
                    concurrentNodes: 2,
                    retries: 4
                }
            };

            const response = await postData('/api/dbot/create_task', taskConfig);

            if (response.error) {
                throw new Error(response.error);
            }

            notifications.success(`DBot task created successfully! Task: ${response.task_name} (ID: ${response.task_id})`);
            this.closeDBoxStrategyModal();

        } catch (error) {
            console.error('DBot task creation error:', error);
            
            // Provide better error messages for common issues
            if (error.message.includes('walletId not found') || error.message.includes('Wallet ID not configured')) {
                notifications.error('DBot Wallet ID not configured. Please go to <a href="/admin/dbot">DBot Settings</a> and add your Wallet ID.', {
                    html: true,
                    duration: 10000
                });
            } else if (error.message.includes('API key not configured')) {
                notifications.error('DBot API key not configured. Please go to <a href="/admin/dbot">DBot Settings</a> and add your API key.', {
                    html: true,
                    duration: 10000
                });
            } else {
                notifications.error(`Failed to create DBot task: ${error.message}`);
            }
        } finally {
            $('#confirm-dbot-strategy').disabled = false;
            $('#confirm-dbot-strategy').innerHTML = '<i class="fas fa-plus"></i> Create DBot Task';
        }
    }

    closeDBoxStrategyModal() {
        const modal = $('#dbotStrategyModal');
        hide(modal);
        this.selectedStrategy = null;
    }

    getScoreClass(score) {
        if (score >= 80) return 'excellent';
        if (score >= 60) return 'good';
        if (score >= 40) return 'average';
        return 'poor';
    }

    hideResults() {
        const resultsSection = $('#results-section');
        const addToWatchlistBtn = $('#add-to-watchlist-btn');
        const addToDbotBtn = $('#add-to-dbot-btn');
        
        hide(resultsSection);
        hide(addToWatchlistBtn);
        hide(addToDbotBtn);
    }

    async addToWatchlist() {
        if (!this.currentAnalysis) {
            notifications.warning('No analysis data available');
            return;
        }

        try {
            const result = await postData('/add_to_watchlist', {
                wallet_address: this.currentAnalysis.wallet_address,
                name: `Wallet ${formatWalletAddress(this.currentAnalysis.wallet_address)}`,
                group: 'Default'
            });

            if (result.success) {
                notifications.success('Wallet added to watchlist!');
                // Update watchlist count in quick stats
                this.loadQuickStats();
            } else {
                throw new Error(result.error || 'Failed to add to watchlist');
            }
        } catch (error) {
            console.error('Add to watchlist error:', error);
            notifications.error(`Failed to add to watchlist: ${error.message}`);
        }
    }

    /**
     * Inject SOL balance + first two tags into the card header actions area.
     */
    _updateHeaderBadges(solBalance, tags) {
        try {
            const cardActionsEl = document.querySelector('#results-section .card-actions');
            if (!cardActionsEl) {
                console.warn('card-actions element not found for header badges');
                return;
            }

            let container = document.getElementById('analysis-badges-placeholder');
            if (!container) {
                container = document.createElement('div');
                container.className = 'analysis-badges';
                cardActionsEl.appendChild(container);
            }

            container.innerHTML = '';

            // Build SOL badge
            const solBadge = document.createElement('span');
            solBadge.className = 'sol-badge';
            solBadge.textContent = `${(+solBalance).toFixed(2)} SOL`;
            container.appendChild(solBadge);

            // Append up to two tag badges
            tags.slice(0, 2).forEach(tag => {
                const tagEl = document.createElement('span');
                tagEl.className = 'bot-tag';
                tagEl.textContent = tag;
                container.appendChild(tagEl);
            });

            container.style.display = 'flex';
        } catch (err) {
            console.error('Failed to update header badges', err);
        }
    }
}

// Global functions for modal
function closeDBoxStrategyModal() {
    if (window.dashboardManager) {
        window.dashboardManager.closeDBoxStrategyModal();
    }
}

// Initialize dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.dashboardManager = new DashboardManager();
    window.dashboardManager.init();
});

// Export for module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { DashboardManager };
} 