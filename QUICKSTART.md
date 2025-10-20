# Quick Start Guide

Get up and running in 3 steps:

## Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

This installs:
- `pandas` - Data manipulation
- `numpy` - Numerical computations
- `yfinance` - Free stock data from Yahoo Finance (last trading day only)
- `lxml` - HTML parsing for S&P 500 ticker list
- `html5lib` - Additional HTML parsing support

## Step 2: Test with Sample Stocks

Before scanning all 503 S&P 500 stocks, test with a small sample:

```bash
python test_scanner.py
```

This will:
- Test with 15 popular stocks (AAPL, MSFT, etc.)
- Show you what output to expect
- Verify everything is working
- Take ~1-2 minutes

## Step 3: Run Scanner

```bash
python flat_ma_scanner.py
```

By default, this scans only the **first 5 stocks** for quick testing.

To scan all ~503 S&P 500 stocks, edit `flat_ma_scanner.py`:
```python
# Change this line:
results = scanner.scan_all(verbose=True, delay=0.5, max_stocks=5)

# To this:
results = scanner.scan_all(verbose=True, delay=0.5, max_stocks=None)
```

- 5 stocks: ~30 seconds
- All stocks: ~15-20 minutes

The scanner will:
- Download 5 days of 2-minute data (needed for SMA 200)
- Analyze only the last trading day for patterns
- Generate a CSV report with matches
- Display progress in real-time

## Understanding the Output

The scanner will create `flat_ma_pattern_report.csv` with columns:

| Column | Description |
|--------|-------------|
| ticker | Stock symbol |
| pattern_percentage | % of time pattern was active (higher = stronger match) |
| continuous_hours | How long pattern held at market close |
| last_price | Current stock price |
| sma_20 | 20-period moving average (on 2-min bars) |
| sma_200 | 200-period moving average (on 2-min bars) |
| avg_volume | Average trading volume |
| timestamp | Last data point time |

## Adjusting Parameters

Edit the parameters in `flat_ma_scanner.py`:

### Number of Stocks to Scan
```python
# Scan first 5 stocks (default - quick test)
results = scanner.scan_all(verbose=True, delay=0.5, max_stocks=5)

# Scan first 50 stocks
results = scanner.scan_all(verbose=True, delay=0.5, max_stocks=50)

# Scan all ~503 S&P 500 stocks
results = scanner.scan_all(verbose=True, delay=0.5, max_stocks=None)
```

### Pattern Detection Sensitivity
```python
detector = FlatMAPatternDetector(
    flatness_threshold=0.003,  # Lower = stricter (0.001 - 0.005)
    parallel_threshold=0.002,  # Lower = stricter (0.001 - 0.005)
    min_hours=3.0,             # Minimum hours pattern must hold
    min_volume=1000000         # Minimum avg volume (filter penny stocks)
)
```

**Too many matches?** Lower the thresholds (e.g., 0.002, 0.001)
**Too few matches?** Raise the thresholds (e.g., 0.004, 0.003)

## Best Practices

1. **Run during or after market hours** - Last trading day data is most complete
2. **Start with test_scanner.py** - Verify it works first
3. **Be patient** - Full scan takes 15-20 minutes
4. **Check the CSV report** - Contains all detected patterns for today
5. **Adjust thresholds** - Based on your specific needs
6. **Run daily** - Scanner only analyzes the most recent trading day

## Troubleshooting

**"No patterns found"**
- Normal - pattern is relatively rare
- Try running at different times
- Adjust thresholds to be more lenient
- Ensure you're running during/after market hours

**"Insufficient data" errors**
- Normal for some stocks
- yfinance doesn't have data for all tickers
- Scanner will skip these automatically

**Slow performance**
- Reduce delay between requests (minimum 0.2s)
- Test with fewer stocks first
- Run during off-peak hours

## What's Next?

1. Review matches in the CSV report
2. Manually verify patterns using a charting tool
3. Set up automated scans (e.g., run every day after market close)
4. Combine with other analysis techniques
5. Track which stocks had breakouts the next day

## Example Automated Daily Scan

Create a shell script `daily_scan.sh`:

```bash
#!/bin/bash
cd /Users/boeriksson/_Trading/FlatMA
source venv/bin/activate  # If using virtual environment
python flat_ma_scanner.py
# Move report with timestamp
mv flat_ma_pattern_report.csv reports/report_$(date +%Y%m%d).csv
```

Run with cron every day at 4:30 PM:
```bash
30 16 * * 1-5 /path/to/daily_scan.sh
```

## Need Help?

See `README.md` for detailed documentation.
