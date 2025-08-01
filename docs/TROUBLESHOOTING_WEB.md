# WHAD Web Interface Troubleshooting Guide 🔧

## Common Issues and Solutions

### 🚨 Getting N/A Values in Analysis Results

**Problem**: Most statistics show "N/A" instead of actual values.

**Solution**: Updated web interface now uses the same `ImprovedWalletAnalyzer` class as the Discord bot.

**Steps to verify fix**:
1. Run `python test_imports.py` to check all dependencies
2. Ensure all core modules are imported correctly
3. Web interface now matches Discord bot analysis exactly

### 🔄 Analysis Takes Too Long

**Expected Behavior**: Analysis typically takes 30-60 seconds for comprehensive wallet analysis.

**What happens**:
- Data fetching: 10-20 seconds
- Metrics calculation: 5-10 seconds
- Score computation: 5-10 seconds
- Excel generation: 10-20 seconds

### ❌ Import Errors

**Run this command to test all imports**:
```bash
python test_imports.py
```

**Common solutions**:
- Install missing dependencies: `pip install -r requirements_web.txt`
- Ensure you're in the correct directory with all WHAD files
- Check that `core/` directory and all `.py` files are present

### 📊 Excel File Not Generated

**Possible causes**:
1. Insufficient data in wallet
2. Write permissions for `temp_excel_files/` directory
3. Excel generation error (analysis continues without it)

**Check logs for messages like**:
- "Excel file generated: filename.xlsx" ✅
- "Failed to generate Excel file: error" ❌

### 🌐 Network Errors

**Error**: "Network error occurred. Please try again later."

**Possible causes**:
- GMGN.ai API rate limiting
- Network connectivity issues
- API endpoint changes

**Solutions**:
- Wait a few minutes and try again
- Check internet connection
- Try with a different wallet address

### 🔍 Wallet Validation Errors

**Error**: "Invalid Solana wallet address"

**Requirements for valid address**:
- 32-44 characters long
- Base58 encoded (valid characters: 123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz)
- Active trading history on Solana

### 📱 Mobile/Responsive Issues

**Solutions**:
- Clear browser cache
- Try desktop browser
- Ensure latest browser version
- Check for JavaScript errors in console

## 🧪 Testing the Fix

### Test with Known Good Wallet
Try these test wallet addresses that should have data:

1. **Active Trader Example**:
   - Time period: 30d
   - Should show: ROI, win rate, position count, etc.

2. **Verification Steps**:
   - All metric cards should show actual numbers
   - Copy score should be 0-100 (not N/A)
   - Excel download should work
   - No "N/A" values in main metrics

### Debug Mode
Enable detailed logging by editing `app.py`:
```python
app.run(debug=True, host='0.0.0.0', port=5000)
```

### Console Logs
Check browser console (F12) for JavaScript errors:
- Network tab: API request/response details
- Console tab: JavaScript errors
- Elements tab: Check if data is loading

## ⚡ Performance Optimization

### Speed Improvements
- Use shorter time periods (7d vs max) for faster analysis
- Close other browser tabs during analysis
- Ensure stable internet connection

### Memory Usage
- Large wallets with 1000+ trades may take longer
- Consider analyzing shorter time periods first
- Clear browser cache if interface becomes slow

## 🔧 Developer Debugging

### Backend Logs
Monitor Python console output for detailed logs:
```
✓ Starting wallet data fetch for ABC123... | Period: 30d
✓ Wallet data fetch completed: 150 records
✓ Processing trading data: 150 positions
✓ Computing wallet score for 150 trades
✓ Excel file generated: whad_analysis_ABC123_1234567890.xlsx
✓ Wallet analysis completed successfully. Score: 75
```

### API Response Structure
The web interface now returns:
```json
{
  "success": true,
  "data": {
    "copyability_score": 75,
    "overall_roi": 123.45,
    "winrate": 67.5,
    // ... all other metrics
  },
  "excel_file": "filename.xlsx"
}
```

### Data Flow
1. **Input Validation** → `validate_wallet_address()`, `validate_time_period()`
2. **Data Fetching** → `WalletPaginator.fetch_all()`
3. **Metrics Calculation** → `calculate_metrics()`
4. **Result Formatting** → `format_results_as_dict()`
5. **Score Computation** → `calculate_wallet_score_and_labels()`
6. **Excel Generation** → `generate_excel_analysis_file()`

## 📞 Getting Help

### Check These First:
1. Run `python test_imports.py`
2. Check console logs (both Python and browser)
3. Try with a known active wallet
4. Verify network connectivity

### Common Log Messages:
- ✅ "Analysis completed successfully" = Working correctly
- ⚠️ "No data found for wallet" = Wallet has no trading history
- ❌ "Network error" = API/connectivity issue
- ❌ "Validation error" = Invalid input

### File Structure Verification:
Ensure these files exist:
```
├── app.py
├── templates/index.html
├── core/
│   ├── __init__.py
│   ├── config.py
│   ├── data_models.py
│   ├── validation.py
│   └── error_handling.py
├── legacy_whad.py
└── requirements_web.txt
```

## 🎯 Expected Results

### Successful Analysis Shows:
- **Copy Score**: 0-100 with colored badge
- **Overall ROI**: Percentage with + or -
- **Win Rate**: Percentage with color coding
- **Financial Data**: Dollar amounts for P&L
- **Trading Stats**: Position counts, streaks
- **Time Metrics**: Hold times in minutes/hours/days
- **Excel Download**: Working download button

### Quality Indicators:
- No "N/A" values in main metrics
- Reasonable numbers (not all zeros)
- Excel file downloads successfully
- Analysis completes in under 2 minutes 