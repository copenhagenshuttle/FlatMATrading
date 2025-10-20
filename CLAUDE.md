# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a technical analysis tool that scans stock markets (US S&P 500, Danish OMX Copenhagen, Swedish OMX Stockholm) to detect a specific intraday pattern: when price, SMA 20, and SMA 200 are simultaneously flat and parallel for 2+ hours before market close. The pattern may indicate consolidation before a potential breakout.

## Running the Scanner

### Interactive Mode (Recommended)
```bash
python flat_ma_scanner.py
```
- Prompts for market selection (US/Denmark/Sweden)
- Prompts for test run (5 stocks) or full scan
- Generates market-specific output files

### Testing Tools
```bash
# Test with sample stocks
python test_scanner.py

# View individual stock charts
python view_stock_sma.py

# Debug scoring system
python test_score.py

# Debug breakthrough detection
python debug_breakthrough.py
```

### Output Files (Market-Specific)
- `{market}_scores.csv` - All stocks with scores (0-100 scale)
- `{market}_pattern_matches.csv` - Only stocks meeting strict threshold
- `{market}_top10_combined.png` - Grid chart of top 10 stocks
- `charts/{TICKER}_chart.png` - Individual candlestick + SMA charts

## Core Architecture

### 1. MarketConfig (dataclass)
Defines market-specific settings:
- **US**: S&P 500, closes 16:00 ET, min_volume 5000
- **Denmark**: OMX Copenhagen (.CO suffix), closes 17:00 CET, min_volume 1000
- **Sweden**: OMX Stockholm (.ST suffix), closes 17:00 CET, min_volume 1000

Handles timezone differences, ticker suffixes, and volume thresholds appropriate for each market size.

### 2. FlatMAPatternDetector
Core detection logic for identifying the flat/parallel pattern:

**Key Parameters:**
- `flatness_threshold` (0.002 = 0.2%): Max slope to consider "flat"
- `parallel_threshold` (0.002 = 0.2%): Max difference between slopes for "parallel"
- `min_hours` (2.0): Minimum duration pattern must hold before close

**Detection Process:**
1. Downloads 5 days of 2-minute intraday data (needed for SMA 200 = 200 bars = 6.7 hours)
2. Calculates SMA 20 and SMA 200 on 2-minute bars
3. Analyzes **only the last trading day** for pattern
4. Measures slopes over rolling 40-minute windows
5. Detects when all three lines (price, SMA 20, SMA 200) are flat AND parallel
6. Focuses on last 2-4 hours (most recent data weighted 80-90%)

**Scoring System (0-100):**
- **Flatness (35 pts)**: How horizontal the lines are (last 2h = 80%, last 4h = 20%)
- **Parallelism (30 pts)**: How similar the slopes are (last 2h = 80%, last 4h = 20%)
- **End Trend (35 pts)**: Penalizes upward/downward trending at close
- **SMA200 strictness**: Requires <0.1% movement for full score

**Breakthrough Detection:**
Compares last 30 minutes vs previous 90 minutes:
- Detects if price moved >0.3% with volume confirmation
- Records direction (up/down) and magnitude
- Used to filter stocks that already broke out vs those still consolidating

### 3. StockScanner
Market-agnostic scanner that:
- Fetches ticker lists:
  - **US**: ~503 stocks from S&P 500 (Wikipedia scraping)
  - **Denmark**: ~152 stocks from OMX Copenhagen All-Share (fallback list)
  - **Sweden**: ~175 stocks from OMX Stockholm All-Share (fallback list)
- Downloads intraday data via yfinance
- Manages parallel scanning with rate limiting
- Generates reports and charts with company names
- Creates combined top-10 visualizations

**Market Hours Handling:**
- US: 09:30-16:00 ET
- Nordic (Denmark/Sweden): 09:00-17:00 CET
- Scanner filters data to regular market hours only

## Data Flow

1. **User Input** → Market selection (US/Denmark/Sweden)
2. **Ticker Fetch** → Wikipedia scraping or comprehensive fallback lists:
   - US: 503 stocks (S&P 500)
   - Denmark: 152 stocks (C25 + mid-cap + small-cap)
   - Sweden: 175 stocks (OMXS30 + large-cap + mid-cap + small-cap sample)
3. **For Each Ticker**:
   - Download 5 days × 2-minute bars via yfinance
   - Filter to last trading day + regular hours
   - Calculate SMAs (needs multi-day data)
   - Score pattern (0-100) with heavy weighting on last 2 hours
   - Detect breakthrough in final 30 minutes
   - Generate candlestick chart with company name
4. **Aggregation**:
   - Save all scores to CSV (sorted by score)
   - Filter pattern matches (score ≥70, duration ≥2h)
   - Create top-10 combined chart

## Key Implementation Details

### Why 5 Days of Data?
- SMA 200 requires 200 bars × 2 minutes = 400 minutes = 6.7 hours
- One trading day = 6.5 hours (195 bars) → insufficient
- Download 5 days but **analyze only last day** for patterns

### Scoring Philosophy
The pattern is most meaningful if it occurs **at the end of the trading day**, not early morning. Therefore:
- Last 2 hours weighted at 70-80%
- Last 4 hours included at 20-30%
- SMA 200 must be nearly flat (<0.1% movement) for high scores
- Trending lines at close heavily penalized

### Chart Generation
Each chart shows 3 panels:
1. Candlesticks + SMA 20 (blue) + SMA 200 (red) with company name
2. Line chart of close price + SMAs
3. Volume bars (green=up, red=down)

Breakthrough indicators displayed as colored badges if detected.

### Volume Filtering
- US stocks: 5000 avg volume minimum (liquid stocks only)
- Nordic stocks: 1000 avg volume (smaller markets, lower threshold)

## Common Modifications

### Adjusting Detection Sensitivity
In `main()` function, lower thresholds = stricter:
```python
detector = FlatMAPatternDetector(
    flatness_threshold=0.001,  # Very strict
    parallel_threshold=0.001,  # Very strict
    min_hours=3.0,             # Longer duration required
)
```

### Adding New Markets
1. Add `MarketConfig.get_xxx_market()` static method
2. Add `get_xxx_tickers()` method to StockScanner
3. Update `get_tickers_for_market()` with new market name
4. Add market option to `main()` menu

### Modifying Chart Appearance
Charts generated in `plot_stock_chart()` method (line ~650). Uses matplotlib with:
- 16x12 figure size
- 3 subplots (price, line chart, volume)
- Company name fetched via yfinance `stock.info['longName']`

## Dependencies

- **pandas**: DataFrame manipulation
- **numpy**: Slope calculations
- **yfinance**: Free delayed stock data from Yahoo Finance
- **matplotlib**: Chart generation
- **lxml/html5lib**: Wikipedia table scraping for ticker lists
- **requests**: HTTP requests with User-Agent headers (avoids 403 errors)

## Data Limitations

- yfinance provides **delayed data** (not real-time)
- 2-minute intraday data only available for last 60 days
- Some stocks may lack data → scanner skips automatically
- Wikipedia scraping may fail → fallback ticker lists used for Nordic markets
- Best run during or after market hours for complete last trading day data

## Testing Approach

When testing changes:
1. Start with `test_scanner.py` (15 known stocks)
2. Run interactive mode with test option (5 stocks)
3. Verify market-specific files are created correctly
4. Check one chart manually to verify visual accuracy
5. Review CSV to confirm scoring makes sense

## File Naming Convention

All output files are prefixed with market name:
- `us_scores.csv`, `denmark_scores.csv`, `sweden_scores.csv`
- `us_top10_combined.png`, etc.
- Individual charts in `charts/` directory with ticker suffix (.CO, .ST, or none)
