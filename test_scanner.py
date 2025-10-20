"""
Test script for Flat MA Pattern Scanner
Tests with a small set of popular stocks before running full S&P 500 scan.
Analyzes only the last trading day's 2-minute data.
"""

from flat_ma_scanner import FlatMAPatternDetector, SP500Scanner


def test_with_sample_stocks():
    """Test the scanner with a small set of popular stocks."""

    print("="*70)
    print("FLAT MA PATTERN SCANNER - TEST MODE")
    print("="*70)
    print("\nThis will test the scanner with a few popular stocks first.")
    print("If it works well, you can run the full S&P 500 scan.")
    print("\nNote: Downloads 5 days of data to calculate SMA 200,")
    print("but only analyzes the last trading day for pattern detection.\n")

    # Popular, high-volume stocks for testing
    test_tickers = [
        'AAPL',   # Apple
        'MSFT',   # Microsoft
        'GOOGL',  # Alphabet
        'AMZN',   # Amazon
        'NVDA',   # NVIDIA
        'TSLA',   # Tesla
        'META',   # Meta
        'JPM',    # JP Morgan
        'V',      # Visa
        'WMT',    # Walmart
        'DIS',    # Disney
        'NFLX',   # Netflix
        'BA',     # Boeing
        'GE',     # General Electric
        'F',      # Ford
    ]

    print(f"Testing with {len(test_tickers)} stocks: {', '.join(test_tickers)}\n")

    # Initialize detector with moderate settings
    detector = FlatMAPatternDetector(
        flatness_threshold=0.003,   # 0.3%
        parallel_threshold=0.002,   # 0.2%
        min_hours=3.0,
        min_volume=1000000
    )

    # Initialize scanner
    scanner = SP500Scanner(detector)

    # Run scan (max_stocks doesn't apply when using custom ticker list)
    print("Starting test scan...\n")
    results = scanner.scan_all(
        tickers=test_tickers,
        verbose=True,
        delay=0.5,  # Be nice to Yahoo servers
        max_stocks=None  # Not needed when using custom ticker list
    )

    # Generate report
    if results:
        print("\n" + "="*70)
        print(f"SUCCESS! Found {len(results)} pattern(s)")
        print("="*70)
        scanner.generate_report(results, "test_pattern_report.csv")

        print("\n" + "="*70)
        print("NEXT STEPS:")
        print("="*70)
        print("1. Review the test results above")
        print("2. If satisfied, run the full S&P 500 scan:")
        print("   python flat_ma_scanner.py")
        print("\n3. To adjust sensitivity, edit the thresholds in flat_ma_scanner.py:")
        print("   - Lower thresholds = stricter detection (fewer matches)")
        print("   - Higher thresholds = looser detection (more matches)")
        print("="*70)
    else:
        print("\n" + "="*70)
        print("No patterns detected in test run")
        print("="*70)
        print("\nThis could mean:")
        print("1. No stocks currently showing the pattern (normal)")
        print("2. Detection settings are too strict")
        print("3. Not enough intraday data available (run during/after market hours)")
        print("\nSuggestions:")
        print("- Try running again during or right after market hours")
        print("- Adjust thresholds in test_scanner.py to be more lenient:")
        print("  flatness_threshold=0.005 (from 0.003)")
        print("  parallel_threshold=0.003 (from 0.002)")
        print("="*70)


def test_single_stock_detailed(ticker='AAPL'):
    """
    Test with a single stock and show detailed output.
    Useful for debugging and understanding the pattern detection.
    """

    print("="*70)
    print(f"DETAILED ANALYSIS FOR {ticker}")
    print("="*70)

    detector = FlatMAPatternDetector(
        flatness_threshold=0.003,
        parallel_threshold=0.002,
        min_hours=3.0,
        min_volume=1000000
    )

    scanner = SP500Scanner(detector)

    # Download data
    print(f"\nDownloading 2-minute data for {ticker}...")
    df = scanner.download_intraday_data(ticker)

    if df is None or len(df) == 0:
        print(f"ERROR: Could not download data for {ticker}")
        print("This could be due to:")
        print("- Market is closed and no recent intraday data available")
        print("- Network issues")
        print("- Invalid ticker symbol")
        return

    print(f"Downloaded {len(df)} bars of 2-minute data")
    print(f"Date range: {df.index[0]} to {df.index[-1]}")
    print(f"Average volume: {df['Volume'].mean():,.0f}")

    # Detect pattern
    print(f"\nAnalyzing pattern for {ticker}...")
    result_df = detector.detect_pattern(df)

    if result_df is None:
        print("ERROR: Not enough data to calculate SMA 200")
        return

    # Show statistics
    total_bars = len(result_df)
    pattern_bars = result_df['pattern_detected'].sum()
    pattern_pct = (pattern_bars / total_bars) * 100

    print(f"\nPattern Statistics:")
    print(f"  Total bars analyzed: {total_bars}")
    print(f"  Bars with pattern: {pattern_bars}")
    print(f"  Pattern percentage: {pattern_pct:.2f}%")

    # Check last few bars
    last_20 = result_df.tail(20)
    recent_pattern = last_20['pattern_detected'].sum()

    print(f"\nRecent activity (last 20 bars = 40 minutes):")
    print(f"  Pattern detected in {recent_pattern}/20 bars ({recent_pattern/20*100:.1f}%)")

    # Show latest values
    latest = result_df.iloc[-1]
    print(f"\nLatest values:")
    print(f"  Price: ${latest['Close']:.2f}")
    print(f"  SMA 20: ${latest['sma_20']:.2f}")
    print(f"  SMA 200: ${latest['sma_200']:.2f}")
    print(f"  Price slope: {latest['price_slope']:.4f} ({latest['price_slope']*100:.2f}%)")
    print(f"  SMA 20 slope: {latest['sma20_slope']:.4f} ({latest['sma20_slope']*100:.2f}%)")
    print(f"  SMA 200 slope: {latest['sma200_slope']:.4f} ({latest['sma200_slope']*100:.2f}%)")

    # Check for pattern before close
    pattern_info = detector.find_pattern_before_close(result_df)

    print("\n" + "="*70)
    if pattern_info:
        print("PATTERN DETECTED!")
        print("="*70)
        print(f"  Pattern match: {pattern_info['pattern_percentage']:.1f}%")
        print(f"  Continuous hours: {pattern_info['continuous_hours']:.2f}")
        print(f"  Continuous bars: {pattern_info['continuous_bars']}")
    else:
        print("NO PATTERN DETECTED")
        print("="*70)
        print("The stock does not meet the pattern criteria.")
        print("Requirements:")
        print(f"  - Price, SMA 20, and SMA 200 must be flat (slope < {detector.flatness_threshold:.2%})")
        print(f"  - All three must be parallel (diff < {detector.parallel_threshold:.2%})")
        print(f"  - Pattern must hold for at least {detector.min_hours} hours")

    print("="*70)


if __name__ == "__main__":
    # Choose which test to run:

    # Option 1: Test with multiple stocks (recommended first step)
    test_with_sample_stocks()

    # Option 2: Detailed analysis of a single stock (for debugging)
    # test_single_stock_detailed('AAPL')
