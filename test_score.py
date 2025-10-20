"""
Test the scoring system on a single stock
"""
from flat_ma_scanner import FlatMAPatternDetector, SP500Scanner

# Initialize detector
detector = FlatMAPatternDetector(
    flatness_threshold=0.005,
    parallel_threshold=0.003,
    min_hours=2.0,
    min_volume=1000000
)

# Initialize scanner
scanner = SP500Scanner(detector)

# Test on a specific ticker
ticker = "A"
print(f"Testing {ticker}...")

result = scanner.scan_single_ticker(
    ticker,
    verbose=True,
    return_dataframe=False,
    return_score_always=True
)

if result:
    print(f"\nResult for {ticker}:")
    for key, value in result.items():
        if key != 'dataframe':
            print(f"  {key}: {value}")
else:
    print(f"No result returned for {ticker}")

# Try downloading data directly to see what's happening
print(f"\n\nTrying to download data directly for {ticker}...")
df = scanner.download_intraday_data(ticker)
if df is not None:
    print(f"Downloaded {len(df)} bars")
    print(f"Date range: {df.index[0]} to {df.index[-1]}")
    print(f"Last trading day: {df.index[-1].date()}")
    print(f"Average volume: {df['Volume'].mean():,.0f}")
else:
    print("Failed to download data")
