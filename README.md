# Flat Moving Average Pattern Scanner

This tool scans S&P 500 stocks to detect a specific trading pattern where SMA 20, SMA 200, and price are horizontal and parallel for at least 3 hours before market close. It analyzes only the last trading day using 2-minute intraday data.

## Pattern Description

The scanner detects when:
- Price, SMA 20, and SMA 200 are all relatively flat (horizontal)
- All three are parallel to each other
- This condition holds for at least 3 hours before market close
- The stock has sufficient trading volume

This pattern may indicate potential breakouts when markets open the next day.

## Installation

1. Install required packages:
```bash
pip install -r requirements.txt
```

## Usage

### Quick Start - Scan First 5 Stocks

```bash
python flat_ma_scanner.py
```

By default, this scans only the first 5 S&P 500 stocks for quick testing.

This will:
1. Fetch current S&P 500 ticker list from Wikipedia
2. Scan the first 5 stocks
3. Download 5 days of 2-minute intraday data (needed for SMA 200 calculation)
4. Analyze only the last trading day for pattern detection
5. Calculate SMA 20 and SMA 200 on 2-minute bars
6. Detect the flat/parallel pattern
7. Generate a CSV report with matches

Expected runtime: ~30 seconds for 5 stocks

### Scan All S&P 500 Stocks

Edit `flat_ma_scanner.py` and change:
```python
# Change from:
results = scanner.scan_all(verbose=True, delay=0.5, max_stocks=5)

# To:
results = scanner.scan_all(verbose=True, delay=0.5, max_stocks=None)
```

Expected runtime: ~15-20 minutes for all ~503 stocks

### Test with Specific Tickers

Edit the `main()` function in `flat_ma_scanner.py`:

```python
# Comment out the full scan:
# results = scanner.scan_all(verbose=True, delay=0.5)

# Test with specific tickers:
test_tickers = ['AAPL', 'MSFT', 'GOOGL', 'TSLA', 'NVDA']
results = scanner.scan_all(tickers=test_tickers, verbose=True, delay=0.5)
```

### Customize Parameters

Adjust detection sensitivity in the `main()` function:

```python
detector = FlatMAPatternDetector(
    flatness_threshold=0.003,  # 0.3% - Lower = stricter "flatness"
    parallel_threshold=0.002,  # 0.2% - Lower = stricter "parallel"
    min_hours=3.0,             # Minimum hours pattern must hold
    min_volume=1000000         # Minimum average daily volume
)
```

**Threshold Guide:**
- `flatness_threshold`: Maximum allowed slope to consider "flat"
  - 0.001 = 0.1% (very strict - almost perfectly flat)
  - 0.003 = 0.3% (moderate - allows slight drift)
  - 0.005 = 0.5% (loose - more matches)

- `parallel_threshold`: Maximum difference between slopes
  - 0.001 = 0.1% (very strict - nearly identical slopes)
  - 0.002 = 0.2% (moderate)
  - 0.005 = 0.5% (loose)

## Output

The scanner generates:

1. **Console output** with real-time progress and matches
2. **CSV report** (`flat_ma_pattern_report.csv`) with columns:
   - `ticker`: Stock symbol
   - `pattern_percentage`: % of bars matching pattern in the window
   - `continuous_hours`: Hours of continuous pattern at market close
   - `last_price`: Latest price
   - `sma_20`: SMA 20 value
   - `sma_200`: SMA 200 value
   - `avg_volume`: Average volume
   - `timestamp`: Last data timestamp

## Example Output

```
Starting scan of 503 tickers...
Configuration:
  Flatness threshold: 0.30%
  Parallel threshold: 0.20%
  Minimum duration: 3.0 hours
  Minimum volume: 1,000,000
  Interval: 2-minute bars
  SMA periods: 20 and 200
----------------------------------------------------------------------
[1/503] Scanning AAPL... No pattern
[2/503] Scanning MSFT... MATCH!
[3/503] Scanning GOOGL... No pattern
...
```

## How It Works

1. **Data Collection**: Downloads 5 days of 2-minute intraday data using yfinance (free, delayed data)
   - Why 5 days? SMA 200 needs 200 bars (400 minutes = ~6.7 hours)
   - A single trading day only has 195 bars (6.5 hours), not enough for SMA 200
   - Downloads 5 days to ensure sufficient data for SMA calculation

2. **SMA Calculation**: Computes SMA 20 and SMA 200 on 2-minute bars
   - SMA 20 = last 40 minutes of data (20 bars × 2 min)
   - SMA 200 = last ~6.7 hours of data (200 bars × 2 min)

3. **Last Day Analysis**: Filters to analyze only the most recent trading day
   - Uses multi-day data for SMA calculation
   - But only checks for pattern on the last trading day

4. **Slope Calculation**: Measures rate of change over rolling 40-minute windows

5. **Pattern Detection**: Identifies when (on the last day):
   - Slope of price, SMA 20, and SMA 200 are all below flatness threshold
   - Differences between slopes are below parallel threshold
   - Pattern persists for 3+ hours before market close (4:00 PM ET)

6. **Filtering**: Only includes stocks with sufficient trading volume

## Data Limitations

- **yfinance limitations**:
  - Scanner downloads 5 days of data (for SMA 200 calculation)
  - But only analyzes the most recent trading day for patterns
  - 2-minute data only available for last 60 days
  - Data is delayed (not real-time)
  - Free tier, no API key required

- **Why 5 days if we only analyze 1 day?**
  - SMA 200 requires 200 bars of data
  - 200 bars × 2 minutes = 400 minutes = 6.7 hours
  - One trading day is only 6.5 hours (195 bars)
  - Need multiple days to have enough historical data for accurate SMA 200

- **Best practice**:
  - Run during market hours or shortly after close for most recent data
  - Add delays between requests (default: 0.5s)
  - Respect Yahoo Finance's servers
  - Scanner is designed for end-of-day pattern detection
  - By default, scans only 5 stocks (change max_stocks for more)

## Troubleshooting

**"Insufficient data" for many stocks:**
- Normal - some stocks may not have intraday data available
- Ensure running during/after market hours

**Too many/few matches:**
- Adjust `flatness_threshold` and `parallel_threshold`
- Lower values = stricter detection
- Higher values = more lenient detection

**Slow scanning:**
- Reduce delay (minimum 0.2s recommended)
- Test with smaller ticker list first
- Run during off-peak hours

## Advanced Usage

### Scan Other Indices

```python
# NASDAQ 100
nasdaq100_tickers = ['AAPL', 'MSFT', ...]  # Add your list

# Dow Jones 30
dow30_tickers = ['AAPL', 'BA', 'CAT', ...]

results = scanner.scan_all(tickers=nasdaq100_tickers, verbose=True)
```

### Save Progress

The scanner doesn't cache data by default. To avoid re-scanning:
1. Run once and save results
2. Filter results programmatically
3. Re-scan only specific tickers if needed

## Theory

This pattern is based on the observation that when:
- Price and moving averages consolidate horizontally before close
- The stock has high trading volume
- There may be potential for a sharp move (rally up or down) at next market open

The pattern indicates equilibrium/consolidation that may precede a breakout.

## Notes

- This is for educational/research purposes
- Past patterns don't guarantee future results
- Always do your own due diligence before trading
- Consider combining with other technical/fundamental analysis

## License

Free to use for personal/educational purposes.
