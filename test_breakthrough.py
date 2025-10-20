"""
Test breakthrough detection on known stocks
"""
from flat_ma_scanner import FlatMAPatternDetector, SP500Scanner

# Initialize detector
detector = FlatMAPatternDetector(
    flatness_threshold=0.002,
    parallel_threshold=0.002,
    min_hours=2.0,
    min_volume=5000
)

# Initialize scanner
scanner = SP500Scanner(detector)

# Test on the 3 stocks that had patterns
test_tickers = ['DAY', 'EA', 'K']

print("Testing breakthrough detection on top 3 pattern matches:\n")
print("="*80)

for ticker in test_tickers:
    result = scanner.scan_single_ticker(
        ticker,
        verbose=False,
        return_dataframe=False,
        return_score_always=True
    )

    if result:
        print(f"\n{ticker}:")
        print(f"  Pattern Score: {result['pattern_score']}")
        print(f"  Breakthrough: {result['breakthrough']}")
        if result['breakthrough']:
            print(f"  Direction: {result['breakthrough_direction']}")
            print(f"  Size: {result['breakthrough_pct']:.2f}%")
        print(f"  SMA200 movement: {result['sma200_movement_pct']:.3f}%")
    else:
        print(f"\n{ticker}: No result")

print("\n" + "="*80)
