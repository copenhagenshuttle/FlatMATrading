"""
Debug breakthrough detection - show actual price movements
"""
from flat_ma_scanner import FlatMAPatternDetector, SP500Scanner
import pandas as pd

# Initialize detector
detector = FlatMAPatternDetector(
    flatness_threshold=0.002,
    parallel_threshold=0.002,
    min_hours=2.0,
    min_volume=5000
)

# Initialize scanner
scanner = SP500Scanner(detector)

# Test on DAY
ticker = "DAY"
print(f"Analyzing {ticker} for breakthrough...\n")

# Download data
df = scanner.download_intraday_data(ticker)
if df is not None:
    # Get last trading day
    last_day = df.index[-1].date()
    df_last_day = df[df.index.date == last_day].copy()

    print(f"Total bars on last day: {len(df_last_day)}")
    print(f"Last timestamp: {df_last_day.index[-1]}")

    if len(df_last_day) >= 60:
        # Last 30 minutes (15 bars)
        last_30min = df_last_day.tail(15)
        # Previous 90 minutes (45 bars before the last 30 min)
        previous_90min = df_last_day.tail(60).head(45)

        print(f"\nLast 30 min bars: {len(last_30min)}")
        print(f"Previous 90 min bars: {len(previous_90min)}")

        if len(last_30min) > 5 and len(previous_90min) > 20:
            # Price change in last 30 min
            price_start_30min = last_30min['Close'].iloc[0]
            price_end_30min = last_30min['Close'].iloc[-1]
            price_change_30min = (price_end_30min - price_start_30min) / price_start_30min

            # Volatility in previous 90 min
            previous_volatility = previous_90min['Close'].std() / previous_90min['Close'].mean()

            # Volume
            avg_vol_previous = previous_90min['Volume'].mean()
            avg_vol_last = last_30min['Volume'].mean()
            volume_ratio = avg_vol_last / avg_vol_previous

            print(f"\n=== ANALYSIS ===")
            print(f"Price at start of last 30min: ${price_start_30min:.2f}")
            print(f"Price at end of last 30min: ${price_end_30min:.2f}")
            print(f"Price change in last 30min: {price_change_30min*100:.3f}%")
            print(f"Previous 90min volatility: {previous_volatility*100:.3f}%")
            print(f"Volume ratio (last/prev): {volume_ratio:.2f}x")

            breakthrough_threshold = max(0.003, previous_volatility * 2)
            print(f"\nBreakthrough threshold: {breakthrough_threshold*100:.3f}%")
            print(f"Meets threshold? {abs(price_change_30min) > breakthrough_threshold}")
            print(f"Volume condition (>1.2x)? {volume_ratio > 1.2}")
            print(f"Strong move (>0.5%)? {abs(price_change_30min) > 0.005}")

            # Show last few prices
            print(f"\n=== LAST 15 BARS (30 minutes) ===")
            print(last_30min[['Close', 'Volume']].tail(15).to_string())

            # Also check last 2 hours for any spikes
            print(f"\n=== LAST 2 HOURS PRICE RANGE ===")
            last_2hrs = df_last_day.tail(60)
            if len(last_2hrs) > 0:
                price_min = last_2hrs['Close'].min()
                price_max = last_2hrs['Close'].max()
                price_range = (price_max - price_min) / price_min * 100
                print(f"Min price: ${price_min:.2f}")
                print(f"Max price: ${price_max:.2f}")
                print(f"Price range: {price_range:.3f}%")

                # Find where max/min occurred
                max_time = last_2hrs['Close'].idxmax()
                min_time = last_2hrs['Close'].idxmin()
                print(f"High at: {max_time}")
                print(f"Low at: {min_time}")
