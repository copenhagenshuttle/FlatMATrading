"""
Flat Moving Average Pattern Scanner
Scans S&P 500 stocks for flat MA pattern on the last trading day using 2-minute data.
Detects when price, SMA 20, and SMA 200 are flat and parallel for 3+ hours before market close.
"""

import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, time, timedelta
from typing import List, Dict, Tuple, Optional
import time as time_module
import warnings
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
from pathlib import Path
from dataclasses import dataclass
warnings.filterwarnings('ignore')


@dataclass
class MarketConfig:
    """Configuration for different stock markets."""
    name: str
    ticker_suffix: str
    market_open_time: time
    market_close_time: time
    timezone: str
    min_volume: int
    currency: str = "USD"

    @staticmethod
    def get_us_market():
        """US Market (S&P 500) configuration."""
        return MarketConfig(
            name="US",
            ticker_suffix="",
            market_open_time=time(9, 30),   # 9:30 AM ET
            market_close_time=time(16, 0),  # 4:00 PM ET
            timezone="America/New_York",
            min_volume=5000,
            currency="USD"
        )

    @staticmethod
    def get_denmark_market():
        """Danish Market (OMX Copenhagen) configuration."""
        return MarketConfig(
            name="Denmark",
            ticker_suffix=".CO",
            market_open_time=time(9, 0),    # 9:00 AM CET
            market_close_time=time(17, 0),  # 5:00 PM CET
            timezone="Europe/Copenhagen",
            min_volume=1000,  # Lower volume for smaller market
            currency="DKK"
        )

    @staticmethod
    def get_sweden_market():
        """Swedish Market (OMX Stockholm) configuration."""
        return MarketConfig(
            name="Sweden",
            ticker_suffix=".ST",
            market_open_time=time(9, 0),    # 9:00 AM CET
            market_close_time=time(17, 0),  # 5:00 PM CET
            timezone="Europe/Stockholm",
            min_volume=1000,  # Lower volume for smaller market
            currency="SEK"
        )


class FlatMAPatternDetector:
    def __init__(
        self,
        flatness_threshold: float = 0.003,  # 0.3% max slope for "flat"
        parallel_threshold: float = 0.002,  # 0.2% max difference for "parallel"
        min_hours: float = 3.0,  # Minimum hours pattern must hold
        min_volume: int = 1000000,  # Minimum average volume filter
    ):
        """
        Initialize the pattern detector.

        Args:
            flatness_threshold: Maximum slope (as % change) to consider "horizontal"
            parallel_threshold: Maximum difference between slopes to consider "parallel"
            min_hours: Minimum hours the pattern must hold before market close
            min_volume: Minimum average daily volume to consider (filters low-volume stocks)
        """
        self.flatness_threshold = flatness_threshold
        self.parallel_threshold = parallel_threshold
        self.min_hours = min_hours
        self.min_volume = min_volume

    def calculate_sma(self, data: pd.Series, period: int) -> pd.Series:
        """Calculate Simple Moving Average."""
        return data.rolling(window=period, min_periods=period).mean()

    def calculate_slope(self, values: pd.Series, window: int = 20) -> pd.Series:
        """
        Calculate the slope (rate of change) over a rolling window.
        Returns normalized slope as percentage change.

        For 2-minute data with window=20, this looks at the last 40 minutes.
        """
        def slope_func(x):
            if len(x) < 2 or pd.isna(x.iloc[-1]) or pd.isna(x.iloc[0]) or x.iloc[0] == 0:
                return np.nan
            # Calculate percentage change over the window
            return (x.iloc[-1] - x.iloc[0]) / x.iloc[0]

        return values.rolling(window=window, min_periods=window).apply(slope_func, raw=False)

    def is_flat(self, slope: float) -> bool:
        """Check if a slope indicates horizontal movement."""
        if pd.isna(slope):
            return False
        return abs(slope) <= self.flatness_threshold

    def is_parallel(self, slope1: float, slope2: float) -> bool:
        """Check if two slopes are parallel (similar)."""
        if pd.isna(slope1) or pd.isna(slope2):
            return False
        return abs(slope1 - slope2) <= self.parallel_threshold

    def detect_pattern(self, df: pd.DataFrame, slope_window: int = 20) -> pd.DataFrame:
        """
        Detect the flat MA pattern in 2-minute data.

        Args:
            df: DataFrame with OHLCV data and datetime index
            slope_window: Number of bars to use for slope calculation (20 bars = 40 min)

        Returns:
            DataFrame with pattern detection results
        """
        if len(df) < 200:
            return None  # Not enough data for SMA 200

        # Create a copy
        result = df.copy()

        # Calculate SMAs on 2-minute bars
        result['sma_20'] = self.calculate_sma(result['Close'], 20)
        result['sma_200'] = self.calculate_sma(result['Close'], 200)

        # Calculate slopes
        result['price_slope'] = self.calculate_slope(result['Close'], slope_window)
        result['sma20_slope'] = self.calculate_slope(result['sma_20'], slope_window)
        result['sma200_slope'] = self.calculate_slope(result['sma_200'], slope_window)

        # Detect flat conditions
        result['price_flat'] = result['price_slope'].apply(self.is_flat)
        result['sma20_flat'] = result['sma20_slope'].apply(self.is_flat)
        result['sma200_flat'] = result['sma200_slope'].apply(self.is_flat)

        # Detect parallel conditions
        result['price_sma20_parallel'] = result.apply(
            lambda row: self.is_parallel(row['price_slope'], row['sma20_slope']),
            axis=1
        )
        result['price_sma200_parallel'] = result.apply(
            lambda row: self.is_parallel(row['price_slope'], row['sma200_slope']),
            axis=1
        )
        result['sma20_sma200_parallel'] = result.apply(
            lambda row: self.is_parallel(row['sma20_slope'], row['sma200_slope']),
            axis=1
        )

        # Overall pattern detected
        result['pattern_detected'] = (
            result['price_flat'] &
            result['sma20_flat'] &
            result['sma200_flat'] &
            result['price_sma20_parallel'] &
            result['price_sma200_parallel'] &
            result['sma20_sma200_parallel']
        )

        return result

    def calculate_pattern_score(
        self,
        df: pd.DataFrame,
        market_close_time: time = time(16, 0)
    ) -> Dict:
        """
        Calculate a 0-100 score for how well the stock fits the flat MA pattern.
        Heavily weights the LAST 2-4 hours (most recent data is most important).
        Returns a score even if the pattern doesn't meet the threshold.

        Returns:
            Dictionary with pattern score and details
        """
        if df is None or 'pattern_detected' not in df.columns:
            return {
                'pattern_score': 0,
                'pattern_found': False,
                'details': 'No data available'
            }

        # Get the last timestamp in the data
        last_time = df.index[-1]
        last_day = last_time.date()

        # Filter to only the last trading day (handle timezone-aware indexes)
        if hasattr(df.index, 'tz') and df.index.tz is not None:
            # Timezone-aware index
            df_last_day = df[df.index.date == last_day].copy()
        else:
            # Timezone-naive index
            df_last_day = df[df.index.date == last_day].copy()

        if len(df_last_day) == 0:
            return {
                'pattern_score': 0,
                'pattern_found': False,
                'details': 'No data for last day'
            }

        # Focus on the LAST 2-4 hours (most important period)
        # Last 60 bars = 2 hours, Last 120 bars = 4 hours
        last_2hrs = df_last_day.tail(60)  # Last 2 hours (most weight)
        last_4hrs = df_last_day.tail(120)  # Last 4 hours (medium weight)

        if len(last_2hrs) < 30:  # Need at least 1 hour of data
            return {
                'pattern_score': 0,
                'pattern_found': False,
                'details': 'Insufficient data in last hours'
            }

        # === SCORING COMPONENTS ===

        # 1. FLATNESS SCORE (0-35 points) - Most important, VERY strict for SMA200
        # Weight: Last 2hrs = 80%, Last 4hrs = 20%

        # For the last 2 hours
        price_flat_2h = last_2hrs['price_flat'].sum() / len(last_2hrs) * 100
        sma20_flat_2h = last_2hrs['sma20_flat'].sum() / len(last_2hrs) * 100
        sma200_flat_2h = last_2hrs['sma200_flat'].sum() / len(last_2hrs) * 100

        # SMA200 EXTRA STRICT CHECK - calculate actual movement percentage
        # SMA200 should barely move at all (< 0.1% = 0.001)
        if len(last_2hrs) > 0:
            sma200_start = last_2hrs['sma_200'].iloc[0]
            sma200_end = last_2hrs['sma_200'].iloc[-1]
            sma200_actual_movement = abs(sma200_end - sma200_start) / sma200_start if sma200_start != 0 else 1.0

            # Apply heavy penalty if SMA200 moves more than 0.1%
            if sma200_actual_movement > 0.001:  # More than 0.1% movement
                sma200_movement_penalty = max(0, 1 - (sma200_actual_movement / 0.002))
            else:
                sma200_movement_penalty = 1.0
        else:
            sma200_movement_penalty = 0.0

        # Combine flatness check with actual movement penalty for SMA200
        sma200_combined_score = (sma200_flat_2h / 100) * sma200_movement_penalty * 100

        avg_flat_2h = (price_flat_2h + sma20_flat_2h + sma200_combined_score) / 3

        # For the last 4 hours
        price_flat_4h = last_4hrs['price_flat'].sum() / len(last_4hrs) * 100
        sma20_flat_4h = last_4hrs['sma20_flat'].sum() / len(last_4hrs) * 100
        sma200_flat_4h = last_4hrs['sma200_flat'].sum() / len(last_4hrs) * 100
        avg_flat_4h = (price_flat_4h + sma20_flat_4h + sma200_flat_4h) / 3

        # Weighted flatness (80% last 2hrs, 20% last 4hrs)
        weighted_flatness = (avg_flat_2h * 0.8) + (avg_flat_4h * 0.2)
        flatness_score = (weighted_flatness / 100) * 35

        # 2. PARALLELISM SCORE (0-30 points)
        # Weight: Last 2hrs = 80%, Last 4hrs = 20%

        # For the last 2 hours
        p_sma20_par_2h = last_2hrs['price_sma20_parallel'].sum() / len(last_2hrs) * 100
        p_sma200_par_2h = last_2hrs['price_sma200_parallel'].sum() / len(last_2hrs) * 100
        sma_par_2h = last_2hrs['sma20_sma200_parallel'].sum() / len(last_2hrs) * 100
        avg_par_2h = (p_sma20_par_2h + p_sma200_par_2h + sma_par_2h) / 3

        # For the last 4 hours
        p_sma20_par_4h = last_4hrs['price_sma20_parallel'].sum() / len(last_4hrs) * 100
        p_sma200_par_4h = last_4hrs['price_sma200_parallel'].sum() / len(last_4hrs) * 100
        sma_par_4h = last_4hrs['sma20_sma200_parallel'].sum() / len(last_4hrs) * 100
        avg_par_4h = (p_sma20_par_4h + p_sma200_par_4h + sma_par_4h) / 3

        # Weighted parallelism (80% last 2hrs, 20% last 4hrs)
        weighted_parallel = (avg_par_2h * 0.8) + (avg_par_4h * 0.2)
        parallel_score = (weighted_parallel / 100) * 30

        # 3. END TREND SCORE (0-35 points) - Check if lines are trending up/down at the end
        # Look at the last 30 bars (1 hour) - lines should be HORIZONTAL, not trending
        # This is CRITICAL - if trending at the end, heavily penalize
        last_hour = last_2hrs.tail(30)

        if len(last_hour) >= 20:
            # Calculate actual slope at the end (should be near zero)
            price_end_slope = abs(last_hour['price_slope'].iloc[-10:].mean()) if 'price_slope' in last_hour.columns else 0
            sma20_end_slope = abs(last_hour['sma20_slope'].iloc[-10:].mean()) if 'sma20_slope' in last_hour.columns else 0
            sma200_end_slope = abs(last_hour['sma200_slope'].iloc[-10:].mean()) if 'sma200_slope' in last_hour.columns else 0

            # Convert slopes to score (smaller slope = higher score)
            # SMA200 must have almost zero slope at the end
            max_slope = self.flatness_threshold
            sma200_max_slope = max_slope * 0.5  # SMA200 should be even flatter

            price_trend_score = max(0, (1 - min(1, price_end_slope / max_slope))) * 12
            sma20_trend_score = max(0, (1 - min(1, sma20_end_slope / max_slope))) * 11
            sma200_trend_score = max(0, (1 - min(1, sma200_end_slope / sma200_max_slope))) * 12

            trend_score = price_trend_score + sma20_trend_score + sma200_trend_score
        else:
            trend_score = 0

        # Total score (0-100): Flatness(35) + Parallel(30) + Trend(35)
        total_score = flatness_score + parallel_score + trend_score

        # Get the continuous stretch at the end
        last_bars = df_last_day.tail(90)  # Last ~3 hours
        continuous_pattern = 0

        for i in range(len(last_bars) - 1, -1, -1):
            if last_bars.iloc[i]['pattern_detected']:
                continuous_pattern += 1
            else:
                break

        continuous_hours = (continuous_pattern * 2) / 60  # 2-minute bars to hours

        # Calculate overall pattern percentage (for reporting)
        pattern_bars_2h = last_2hrs['pattern_detected'].sum()
        pattern_percentage_2h = (pattern_bars_2h / len(last_2hrs)) * 100

        # Determine if pattern is "found" based on stricter threshold
        pattern_found = total_score >= 70 and continuous_hours >= self.min_hours

        # === BREAKTHROUGH DETECTION ===
        # Detect if price spiked/broke out in the last hour before close
        breakthrough_detected = False
        breakthrough_pct = 0.0
        breakthrough_direction = "none"

        if len(df_last_day) >= 60:  # Need at least 2 hours of data
            # Compare last 30 minutes (15 bars) to previous 1.5 hours (45 bars)
            last_30min = df_last_day.tail(15)
            previous_90min = df_last_day.tail(60).head(45)

            if len(last_30min) > 5 and len(previous_90min) > 20:
                # Calculate price change in last 30 min
                price_start_30min = last_30min['Close'].iloc[0]
                price_end_30min = last_30min['Close'].iloc[-1]
                price_change_30min = (price_end_30min - price_start_30min) / price_start_30min

                # Calculate typical volatility in previous 90 min
                previous_volatility = previous_90min['Close'].std() / previous_90min['Close'].mean()

                # Also check volume spike
                avg_vol_previous = previous_90min['Volume'].mean()
                avg_vol_last = last_30min['Volume'].mean()
                volume_ratio = avg_vol_last / avg_vol_previous if avg_vol_previous > 0 else 1.0

                # Breakthrough criteria:
                # 1. Price moved more than 0.3% in last 30 min
                # 2. OR price moved more than 2x typical volatility
                # 3. With volume increase OR strong move
                breakthrough_threshold = max(0.003, previous_volatility * 2)

                if abs(price_change_30min) > breakthrough_threshold:
                    # Check if this is a real breakthrough (with volume confirmation OR strong move)
                    if volume_ratio > 1.2:  # 20% volume increase
                        breakthrough_detected = True
                        breakthrough_pct = abs(price_change_30min) * 100
                        breakthrough_direction = "up" if price_change_30min > 0 else "down"
                    elif abs(price_change_30min) > 0.005:  # Strong move (>0.5%)
                        breakthrough_detected = True
                        breakthrough_pct = abs(price_change_30min) * 100
                        breakthrough_direction = "up" if price_change_30min > 0 else "down"

        return {
            'pattern_score': round(total_score, 1),
            'pattern_found': pattern_found,
            'pattern_percentage': round(pattern_percentage_2h, 1),
            'flatness_percentage': round(weighted_flatness, 1),
            'parallel_percentage': round(weighted_parallel, 1),
            'sma200_flatness': round(sma200_combined_score, 1),
            'sma200_movement_pct': round(sma200_actual_movement * 100, 3) if len(last_2hrs) > 0 else 0,
            'breakthrough': breakthrough_detected,
            'breakthrough_pct': round(breakthrough_pct, 2),
            'breakthrough_direction': breakthrough_direction,
            'continuous_bars': continuous_pattern,
            'continuous_hours': round(continuous_hours, 2),
            'last_price': df_last_day['Close'].iloc[-1],
            'sma_20': df_last_day['sma_20'].iloc[-1],
            'sma_200': df_last_day['sma_200'].iloc[-1],
            'volume': df_last_day['Volume'].iloc[-1],
            'avg_volume': df_last_day['Volume'].mean(),
            'timestamp': last_time,
            'details': f'Flat:{flatness_score:.1f}, Parallel:{parallel_score:.1f}, Trend:{trend_score:.1f} | SMA200move:{round(sma200_actual_movement * 100, 3) if len(last_2hrs) > 0 else 0}%'
        }

    def find_pattern_before_close(
        self,
        df: pd.DataFrame,
        market_close_time: time = time(16, 0)
    ) -> Optional[Dict]:
        """
        Check if pattern exists for at least min_hours before market close on the last trading day.
        Now returns the calculated score as well.

        Returns:
            Dictionary with pattern info if found, None otherwise
        """
        score_result = self.calculate_pattern_score(df, market_close_time)

        if score_result['pattern_found']:
            return score_result

        return None


class StockScanner:
    def __init__(self, detector: FlatMAPatternDetector, market_config: MarketConfig):
        """
        Initialize the stock market scanner.

        Args:
            detector: FlatMAPatternDetector instance
            market_config: MarketConfig for the target market
        """
        self.detector = detector
        self.market_config = market_config

    def get_sp500_tickers(self) -> List[str]:
        """Fetch current S&P 500 ticker list from Wikipedia."""
        try:
            import requests
            url = 'https://en.wikipedia.org/wiki/List_of_S%26P_500_companies'

            # Add headers to avoid 403 Forbidden error
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }

            response = requests.get(url, headers=headers)
            response.raise_for_status()

            table = pd.read_html(response.text)[0]
            tickers = table['Symbol'].tolist()

            # Clean tickers (replace . with -)
            tickers = [ticker.replace('.', '-') for ticker in tickers]

            print(f"Fetched {len(tickers)} S&P 500 tickers")
            return tickers
        except Exception as e:
            print(f"Error fetching S&P 500 tickers: {e}")
            return []

    def get_copenhagen_tickers(self) -> List[str]:
        """Fetch Danish stocks from OMX Copenhagen (using NordNet curated list)."""
        print("Loading curated NordNet Danish stock list...")

        try:
            # Import the curated NordNet ticker list
            from denmark_tickers_nordnet import get_yfinance_tickers
            tickers = get_yfinance_tickers()
            print(f"Loaded {len(tickers)} verified NordNet tickers")
            return tickers
        except ImportError:
            print("Could not import NordNet ticker list, using fallback...")
            return self._get_fallback_copenhagen_tickers()

    def _fetch_copenhagen_from_multiple_sources(self) -> List[str]:
        """Try to fetch from multiple sources."""
        import requests

        # Source 1: Try Nasdaq Nordic website directly
        try:
            # This would require scraping the Nasdaq Nordic site
            # For now, we'll rely on the comprehensive fallback list
            pass
        except Exception as e:
            pass

        # Source 2: Try Wikipedia lists
        try:
            urls = [
                'https://en.wikipedia.org/wiki/List_of_companies_listed_on_Nasdaq_Copenhagen',
                'https://en.wikipedia.org/wiki/OMX_Copenhagen_25'
            ]

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }

            all_tickers = []
            for url in urls:
                try:
                    response = requests.get(url, headers=headers, timeout=10)
                    response.raise_for_status()
                    tables = pd.read_html(response.text)

                    for table in tables:
                        # Look for ticker/symbol columns
                        for col in ['Ticker', 'Symbol', 'Code']:
                            if col in table.columns:
                                ticker_list = table[col].tolist()
                                all_tickers.extend([str(t) for t in ticker_list if isinstance(t, str) and len(t) < 10])
                except:
                    continue

            if all_tickers:
                # Clean and add .CO suffix
                unique_tickers = list(set(all_tickers))
                tickers = [f"{ticker}.CO" if not ticker.endswith('.CO') else ticker
                          for ticker in unique_tickers if ticker and not ticker.startswith('http')]
                return tickers
        except Exception as e:
            print(f"Wikipedia fetch failed: {e}")

        return []

    def _get_fallback_copenhagen_tickers(self) -> List[str]:
        """Comprehensive fallback list of Copenhagen stocks (OMX Copenhagen All-Share)."""
        # OMX Copenhagen 25 (largest stocks)
        c25_tickers = [
            'NOVO-B.CO', 'DSV.CO', 'MAERSK-B.CO', 'ORSTED.CO', 'NZYM-B.CO',
            'DEMANT.CO', 'COLO-B.CO', 'VWS.CO', 'GMAB.CO', 'PNDORA.CO',
            'CARL-B.CO', 'CHR.CO', 'TRYG.CO', 'AMBU-B.CO', 'DANSKE.CO',
            'GN.CO', 'JYSK.CO', 'RBREW.CO', 'SIM.CO', 'NETC.CO',
            'ISS.CO', 'SYDB.CO', 'FLS.CO', 'ROCK-B.CO', 'NDA-DKK.CO'
        ]

        # Mid-cap stocks
        midcap_tickers = [
            'ALMB.CO', 'BAVA.CO', 'CBRAIN.CO', 'CHEMM.CO', 'DJUR.CO',
            'GBRF.CO', 'GMS.CO', 'GYLD.CO', 'HPSH.CO', 'KITAG-B.CO',
            'LUXOR-B.CO', 'NNIT.CO', 'NKT.CO', 'PAAL-B.CO', 'PARKEN.CO',
            'RILBA.CO', 'RILBA-PB.CO', 'BRNZ.CO', 'SPAR-GA.CO', 'SPAR-GB.CO',
            'SPNO.CO', 'SPNOV.CO', 'SPNNOV.CO', 'SPRZA.CO', 'SPTN.CO',
            'TOP.CO', 'TORM.CO', 'SOLAR-B.CO', 'SCHBS.CO', 'RILHUS.CO',
            'MATAS.CO', 'JUTB.CO', 'GRLA.CO', 'FLUG-B.CO', 'DNORD.CO'
        ]

        # Small-cap stocks (sample - there are many more)
        smallcap_tickers = [
            'AKBIE-B.CO', 'ALKAL.CO', 'ALMSE.CO', 'AMHUS.CO', 'ASTK.CO',
            'BALK.CO', 'BIOS.CO', 'BIRDI.CO', 'BANG-B.CO', 'CAPD-B.CO',
            'CBHLD.CO', 'CNORD.CO', 'COWI.CO', 'DAL.CO', 'DLH.CO',
            'DLTA-B.CO', 'DNMO.CO', 'ECHO.CO', 'ELIT-B.CO', 'EPI-B.CO',
            'EUROS.CO', 'FAERG.CO', 'GABR.CO', 'GBUND.CO', 'GEVP.CO',
            'GREEN-B.CO', 'HAFB.CO', 'HART-B.CO', 'HAWL-B.CO', 'HLM-B.CO',
            'HLIND.CO', 'HOUSE.CO', 'HVID.CO', 'HYNB.CO', 'HYGEA.CO',
            'IGSM.CO', 'IMNF.CO', 'JELF-B.CO', 'JOST-B.CO', 'KLEE.CO',
            'LUNI-B.CO', 'LYFA.CO', 'MSFT-B.CO', 'MOND-B.CO', 'MONTY.CO',
            'MRSPD-B.CO', 'MULTI-B.CO', 'NETC-SEK.CO', 'NLFSK.CO', 'NTR.CO',
            'NTR-W.CO', 'OBRA.CO', 'ORPHA.CO', 'OSTFD-B.CO', 'OSTRF.CO',
            'PAAL-A.CO', 'PARK-B.CO', 'PRFI-B.CO', 'PRFUS.CO', 'RBOE.CO',
            'REGH.CO', 'RILMF.CO', 'ROTH-B.CO', 'RULLE.CO', 'SANF-B.CO',
            'SAXO.CO', 'SCANDX.CO', 'SCHA-B.CO', 'SDRB-B.CO', 'SHIP.CO',
            'SISSB.CO', 'SITCOM-B.CO', 'SKAK-B.CO', 'SPAREK.CO', 'SPGNO.CO',
            'SPNOD.CO', 'STRAIT.CO', 'STRIN-B.CO', 'SYPI.CO', 'THBIO.CO',
            'TLEV.CO', 'TORM-B.CO', 'TORST.CO', 'TRAD.CO', 'TSF.CO',
            'VAGAR.CO', 'VILBR.CO', 'VIRO.CO', 'VLFB.CO', 'WINSOL.CO',
            'ZEAL.CO', 'ZGE-B.CO'
        ]

        # Combine all tickers
        all_tickers = c25_tickers + midcap_tickers + smallcap_tickers
        print(f"Using comprehensive fallback list of {len(all_tickers)} Copenhagen stocks")
        return all_tickers

    def get_stockholm_tickers(self) -> List[str]:
        """Fetch Swedish stocks from OMX Stockholm (using curated list of 200 most traded)."""
        print("Loading curated Swedish stock list (200 most traded)...")

        try:
            # Import the curated Swedish ticker list
            from sweden_tickers_user import get_yfinance_tickers
            tickers = get_yfinance_tickers()
            print(f"Loaded {len(tickers)} verified Swedish tickers")
            return tickers
        except ImportError:
            print("Could not import Swedish ticker list, using fallback...")
            return self._get_fallback_stockholm_tickers()

    def _fetch_stockholm_from_multiple_sources(self) -> List[str]:
        """Try to fetch from multiple sources."""
        import requests

        try:
            urls = [
                'https://en.wikipedia.org/wiki/List_of_companies_listed_on_Nasdaq_Stockholm',
                'https://en.wikipedia.org/wiki/OMX_Stockholm_30'
            ]

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }

            all_tickers = []
            for url in urls:
                try:
                    response = requests.get(url, headers=headers, timeout=10)
                    response.raise_for_status()
                    tables = pd.read_html(response.text)

                    for table in tables:
                        for col in ['Ticker', 'Symbol', 'Code']:
                            if col in table.columns:
                                ticker_list = table[col].tolist()
                                all_tickers.extend([str(t) for t in ticker_list if isinstance(t, str) and len(t) < 10])
                except:
                    continue

            if all_tickers:
                unique_tickers = list(set(all_tickers))
                tickers = [f"{ticker}.ST" if not ticker.endswith('.ST') else ticker
                          for ticker in unique_tickers if ticker and not ticker.startswith('http')]
                return tickers
        except Exception as e:
            print(f"Wikipedia fetch failed: {e}")

        return []

    def _get_fallback_stockholm_tickers(self) -> List[str]:
        """Comprehensive fallback list of Stockholm stocks (OMX Stockholm All-Share)."""
        # OMXS30 (largest stocks)
        omxs30_tickers = [
            'ABB.ST', 'ALFA.ST', 'ASSA-B.ST', 'ATCO-A.ST', 'ATCO-B.ST',
            'AZN.ST', 'BOL.ST', 'ELUX-B.ST', 'EPI-A.ST', 'EPI-B.ST',
            'ERIC-B.ST', 'EVO.ST', 'GETI-B.ST', 'HM-B.ST', 'HEXA-B.ST',
            'INVE-B.ST', 'NIBE-B.ST', 'SAND.ST', 'SCA-B.ST', 'SEB-A.ST',
            'SHB-A.ST', 'SKA-B.ST', 'SKF-B.ST', 'SWED-A.ST', 'SWMA.ST',
            'TEL2-B.ST', 'TELIA.ST', 'VOLV-A.ST', 'VOLV-B.ST', 'HFH.ST'
        ]

        # Large-cap stocks
        largecap_tickers = [
            'AXFO.ST', 'BILL.ST', 'CAST.ST', 'EMBRAC-B.ST', 'ESSITY-B.ST',
            'GTAXA.ST', 'GTAXB.ST', 'HUSQ-A.ST', 'HUSQ-B.ST', 'ICA.ST',
            'KINV-B.ST', 'LATO-B.ST', 'LUND-B.ST', 'NCC-B.ST', 'PEAB-B.ST',
            'SAAB-B.ST', 'SCANIA-B.ST', 'SECU-B.ST', 'SKA-A.ST', 'SOM-A.ST',
            'SSAB-A.ST', 'SSAB-B.ST', 'STER-A.ST', 'SWOL-B.ST', 'TREL-B.ST'
        ]

        # Mid-cap stocks
        midcap_tickers = [
            'AAK.ST', 'ACAN-B.ST', 'ACCT.ST', 'ADDT-B.ST', 'AEC.ST',
            'AFRY.ST', 'ALIV-SDB.ST', 'AMBEA.ST', 'AMIC.ST', 'ATRLJ-B.ST',
            'ATTN.ST', 'AUSTR.ST', 'AXOL.ST', 'BAER.ST', 'BALCO.ST',
            'BEIJ-B.ST', 'BERGM.ST', 'BERZ-B.ST', 'BETSS-B.ST', 'BETS-B.ST',
            'BHG.ST', 'BIOG-B.ST', 'BINV.ST', 'BJT.ST', 'BONAV-A.ST',
            'BONAV-B.ST', 'BONG.ST', 'BOOZT.ST', 'BULTEN.ST', 'BUFAB.ST',
            'BTS-B.ST', 'CALX.ST', 'CAR.ST', 'CATE.ST', 'CIBUS.ST',
            'CEVI.ST', 'CLA-B.ST', 'CNC.ST', 'COIC.ST', 'COLL.ST',
            'CORE-PREF.ST', 'CTT.ST', 'CTM.ST', 'DAI-A.ST', 'DCCO-A.ST',
            'DCCO-B.ST', 'DEDI.ST', 'DIOS.ST', 'DOM.ST', 'DUNI.ST',
            'EES.ST', 'ELAS-B.ST', 'ELK.ST', 'ENDO.ST', 'ENRO.ST',
            'EPIS-B.ST', 'EQT.ST', 'FABG.ST', 'FAG.ST', 'FAST.ST',
            'FING-B.ST', 'FNOX.ST', 'FPAR-A.ST', 'FPAR-C.ST', 'FPAR-D.ST'
        ]

        # Small-cap stocks (sample)
        smallcap_tickers = [
            'GARO.ST', 'GHP.ST', 'GOTE-A.ST', 'GPPH.ST', 'GRNG.ST',
            'GWG.ST', 'HANZA.ST', 'HEBA-B.ST', 'HELIO.ST', 'HEMI.ST',
            'HKSOL-B.ST', 'HOL-B.ST', 'HOME.ST', 'HPOL-B.ST', 'IAR-B.ST',
            'IMINT.ST', 'INDT.ST', 'INDU-A.ST', 'INDU-C.ST', 'INTRUM.ST',
            'INWI.ST', 'JHAB.ST', 'JM.ST', 'JOR-B.ST', 'KAHL.ST',
            'KAM.ST', 'KARO.ST', 'KIND-SDB.ST', 'KLOV-B.ST', 'KOPY.ST',
            'LAGR-B.ST', 'LOOMIS.ST', 'LUMH.ST', 'LUMI.ST', 'MAGN-B.ST',
            'MCOV-B.ST', 'MEAB-B.ST', 'MIC.ST', 'MIPS.ST', 'MSON-A.ST',
            'MSON-B.ST', 'MTG-A.ST', 'MTG-B.ST', 'MUNTERS.ST', 'MYTI.ST',
            'NAXS.ST', 'NETI-B.ST', 'NEWA-B.ST', 'NHY.ST', 'NMAN.ST',
            'NONG.ST', 'NOTE.ST', 'NOVC.ST', 'NP3.ST', 'ONCO.ST'
        ]

        all_tickers = omxs30_tickers + largecap_tickers + midcap_tickers + smallcap_tickers
        print(f"Using comprehensive fallback list of {len(all_tickers)} Stockholm stocks")
        return all_tickers

    def get_tickers_for_market(self) -> List[str]:
        """Get tickers based on the configured market."""
        if self.market_config.name == "US":
            return self.get_sp500_tickers()
        elif self.market_config.name == "Denmark":
            return self.get_copenhagen_tickers()
        elif self.market_config.name == "Sweden":
            return self.get_stockholm_tickers()
        else:
            print(f"Unknown market: {self.market_config.name}")
            return []

    def download_intraday_data(
        self,
        ticker: str,
        period: str = "5d",
        interval: str = "2m"
    ) -> Optional[pd.DataFrame]:
        """
        Download 2-minute intraday data for a ticker.
        Downloads multiple days to ensure SMA 200 can be calculated (needs 200 bars = ~6.7 hours),
        but only the last trading day will be analyzed for pattern detection.

        Args:
            ticker: Stock ticker symbol
            period: Data period (5d to ensure enough data for SMA 200)
            interval: Data interval (2m for 2-minute bars)

        Returns:
            DataFrame with OHLCV data or None if error
        """
        try:
            stock = yf.Ticker(ticker)
            df = stock.history(period=period, interval=interval)

            if df.empty:
                return None

            # Filter to market-specific trading hours
            market_open = self.market_config.market_open_time.strftime('%H:%M')
            market_close = self.market_config.market_close_time.strftime('%H:%M')

            # Only apply filter if we have time info
            try:
                df = df.between_time(market_open, market_close)
            except Exception:
                # If between_time fails, keep all data
                pass

            return df

        except Exception as e:
            return None

    def scan_single_ticker(
        self,
        ticker: str,
        verbose: bool = False,
        return_dataframe: bool = False,
        return_score_always: bool = False
    ) -> Optional[Dict]:
        """
        Scan a single ticker for the pattern.

        Args:
            ticker: Stock ticker symbol
            verbose: Print progress messages
            return_dataframe: If True, include the DataFrame in the result even if no pattern
            return_score_always: If True, always return score data even if no pattern match

        Returns:
            Dictionary with results (and optionally DataFrame) or None
        """
        try:
            # Download data
            df = self.download_intraday_data(ticker)

            if df is None or len(df) < 200:
                if verbose:
                    print(f"  {ticker}: Insufficient data")
                return None

            # Check volume filter
            avg_volume = df['Volume'].mean()
            if avg_volume < self.detector.min_volume:
                if verbose:
                    print(f"  {ticker}: Low volume ({avg_volume:,.0f})")
                # Still return data if requested (for charting/scoring)
                if return_dataframe or return_score_always:
                    result_df = self.detector.detect_pattern(df)
                    if result_df is not None:
                        score_info = self.detector.calculate_pattern_score(result_df)
                        score_info['ticker'] = ticker
                        if return_dataframe:
                            score_info['dataframe'] = result_df
                        return score_info
                return None

            # Detect pattern
            result_df = self.detector.detect_pattern(df)

            if result_df is None:
                return None

            # Calculate score (always)
            score_info = self.detector.calculate_pattern_score(result_df)
            score_info['ticker'] = ticker

            if return_dataframe:
                score_info['dataframe'] = result_df

            # Check if pattern was found
            if score_info['pattern_found']:
                if verbose:
                    print(f"  {ticker}: PATTERN FOUND! Score: {score_info['pattern_score']}")
                return score_info
            else:
                if verbose:
                    print(f"  {ticker}: Score: {score_info['pattern_score']}")
                # Return score info if requested
                if return_score_always or return_dataframe:
                    return score_info
                return None

        except Exception as e:
            if verbose:
                print(f"  {ticker}: Error - {e}")
            return None

    def scan_all(
        self,
        tickers: Optional[List[str]] = None,
        delay: float = 0.5,
        verbose: bool = True,
        max_stocks: Optional[int] = None,
        create_charts: bool = True,
        charts_dir: str = None
    ) -> List[Dict]:
        """
        Scan stocks for the pattern based on configured market.

        Args:
            tickers: List of tickers to scan (if None, fetches from market config)
            delay: Delay in seconds between requests
            verbose: Print progress
            max_stocks: Maximum number of stocks to scan (None = scan all)
            create_charts: If True, create charts for matched patterns
            charts_dir: Directory to save charts (if None, uses charts/{market_name})

        Returns:
            List of dictionaries with pattern matches
        """
        if tickers is None:
            tickers = self.get_tickers_for_market()

        if not tickers:
            print("No tickers to scan")
            return []

        # Set market-specific charts directory if not specified
        if charts_dir is None:
            market_name = self.market_config.name.lower()
            charts_dir = f"charts/{market_name}"

        # Limit number of stocks if specified
        if max_stocks is not None and max_stocks > 0:
            tickers = tickers[:max_stocks]

        results = []
        total = len(tickers)

        print(f"\nStarting scan of {total} {self.market_config.name} tickers...")
        print(f"Configuration:")
        print(f"  Market: {self.market_config.name}")
        print(f"  Market close time: {self.market_config.market_close_time.strftime('%H:%M')} {self.market_config.timezone}")
        print(f"  Flatness threshold: {self.detector.flatness_threshold:.2%}")
        print(f"  Parallel threshold: {self.detector.parallel_threshold:.2%}")
        print(f"  Minimum duration: {self.detector.min_hours} hours")
        print(f"  Minimum volume: {self.market_config.min_volume:,}")
        print(f"  Max stocks to scan: {max_stocks if max_stocks else 'All'}")
        print(f"  Create charts: {create_charts}")
        print(f"  Data: Last trading day analyzed (5 days downloaded for SMA 200)")
        print(f"  Interval: 2-minute bars")
        print(f"  SMA periods: 20 and 200")
        print("-" * 70)

        start_time = time_module.time()

        all_scores = []  # Store ALL results with scores

        for i, ticker in enumerate(tickers, 1):
            if verbose:
                print(f"[{i}/{total}] Scanning {ticker}...", end=" ")

            # Always return dataframe and score
            result = self.scan_single_ticker(
                ticker,
                verbose=False,
                return_dataframe=create_charts,
                return_score_always=True
            )

            # Store score info for ALL stocks
            if result:
                # Make a copy without dataframe for storage
                score_only = {k: v for k, v in result.items() if k != 'dataframe'}
                all_scores.append(score_only)

            # Create chart for ALL stocks (not just pattern matches)
            if create_charts and result and 'dataframe' in result:
                df = result.pop('dataframe')  # Remove DataFrame before storing result
                try:
                    # Pass pattern_info only if pattern was found
                    pattern_info = result if result.get('pattern_found') else None
                    self.plot_stock_chart(ticker, df, pattern_info, output_dir=charts_dir)
                except Exception as e:
                    print(f"\n  Warning: Could not create chart for {ticker}: {e}")

            # Store in results list if pattern was found
            if result and result.get('pattern_found'):
                results.append(result)
                if verbose:
                    print(f"MATCH! Score: {result.get('pattern_score', 0)}")
            else:
                if verbose:
                    score = result.get('pattern_score', 0) if result else 0
                    print(f"Score: {score}")

            # Rate limiting
            time_module.sleep(delay)

            # Progress update every 50 tickers
            if i % 50 == 0:
                elapsed = time_module.time() - start_time
                rate = i / elapsed
                remaining = (total - i) / rate
                print(f"\n  Progress: {i}/{total} ({i/total*100:.1f}%) - "
                      f"Elapsed: {elapsed/60:.1f}min - "
                      f"ETA: {remaining/60:.1f}min - "
                      f"Matches: {len(results)}\n")

        elapsed = time_module.time() - start_time
        print(f"\n{'='*70}")
        print(f"Scan complete!")
        print(f"  Total tickers scanned: {total}")
        print(f"  Patterns found: {len(results)}")
        print(f"  Stocks with scores: {len(all_scores)}")
        print(f"  Time elapsed: {elapsed/60:.2f} minutes")
        print(f"  Average time per ticker: {elapsed/total:.2f} seconds")
        if create_charts and results:
            print(f"  Charts saved to: {charts_dir}/")
        print(f"{'='*70}\n")

        return results, all_scores

    def get_company_name(self, ticker: str) -> str:
        """Get the full company name for a ticker."""
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            if 'longName' in info:
                return info['longName']
            elif 'shortName' in info:
                return info['shortName']
            else:
                return ticker
        except:
            return ticker

    def plot_stock_chart(
        self,
        ticker: str,
        df: pd.DataFrame,
        pattern_info: Optional[Dict] = None,
        output_dir: str = "charts"
    ):
        """
        Create a chart showing candlesticks, price, and SMA curves for any stock.

        Args:
            ticker: Stock ticker symbol
            df: DataFrame with pattern detection results
            pattern_info: Optional dictionary with pattern information (None if no pattern)
            output_dir: Directory to save charts
        """
        # Create output directory if it doesn't exist
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        # Get company name
        company_name = self.get_company_name(ticker)

        # Get the last trading day data
        last_day = df.index[-1].date()
        df_last_day = df[df.index.date == last_day].copy()

        # Matplotlib converts timezone-aware datetimes to UTC for display
        # Strip timezone to display local times as-is
        if df_last_day.index.tz is not None:
            df_last_day.index = df_last_day.index.tz_localize(None)

        # Create figure with 3 subplots
        fig = plt.figure(figsize=(16, 12))
        gs = fig.add_gridspec(3, 1, height_ratios=[2, 1, 1], hspace=0.3)
        ax1 = fig.add_subplot(gs[0])
        ax2 = fig.add_subplot(gs[1], sharex=ax1)
        ax3 = fig.add_subplot(gs[2], sharex=ax1)

        # Title with company name and pattern info if available
        if pattern_info:
            title = (f'{ticker} - {company_name}\n'
                    f'Pattern Match: {pattern_info["pattern_percentage"]:.1f}% | '
                    f'Score: {pattern_info["pattern_score"]:.1f} | '
                    f'Duration: {pattern_info["continuous_hours"]:.1f} hours')
        else:
            title = f'{ticker} - {company_name}\n{last_day}'
        fig.suptitle(title, fontsize=14, fontweight='bold')

        # Plot 1: Candlesticks and SMAs
        # Draw candlesticks
        width = 0.0005  # Width of candlestick in days
        for idx, row in df_last_day.iterrows():
            # Determine color
            color = 'green' if row['Close'] >= row['Open'] else 'red'

            # Draw the high-low line (wick)
            ax1.plot([idx, idx], [row['Low'], row['High']],
                    color=color, linewidth=0.5, alpha=0.8)

            # Draw the open-close rectangle (body)
            height = abs(row['Close'] - row['Open'])
            bottom = min(row['Open'], row['Close'])
            rect = Rectangle((mdates.date2num(idx) - width/2, bottom),
                           width, height,
                           facecolor=color, edgecolor=color, alpha=0.8)
            ax1.add_patch(rect)

        # Plot SMAs on top of candlesticks
        ax1.plot(df_last_day.index, df_last_day['sma_20'],
                label='SMA 20', color='blue', linewidth=2, alpha=0.9)
        ax1.plot(df_last_day.index, df_last_day['sma_200'],
                label='SMA 200', color='red', linewidth=2, alpha=0.9)

        # Highlight pattern detection areas if pattern exists
        if pattern_info and 'pattern_detected' in df_last_day.columns:
            pattern_bars = df_last_day[df_last_day['pattern_detected']]
            if len(pattern_bars) > 0:
                ax1.scatter(pattern_bars.index, pattern_bars['Close'],
                           color='yellow', alpha=0.5, s=50, label='Pattern Detected',
                           zorder=10, edgecolors='orange', linewidth=1.5)

        ax1.set_ylabel('Price ($)', fontsize=11)
        ax1.legend(loc='best', fontsize=10)
        ax1.grid(True, alpha=0.3)
        ax1.set_title('Candlesticks and Moving Averages (2-minute bars)', fontsize=12)

        # Add price info text
        last_price = df_last_day['Close'].iloc[-1]
        sma_20_val = df_last_day['sma_20'].iloc[-1] if not pd.isna(df_last_day['sma_20'].iloc[-1]) else 0
        sma_200_val = df_last_day['sma_200'].iloc[-1] if not pd.isna(df_last_day['sma_200'].iloc[-1]) else 0
        avg_volume = df_last_day['Volume'].mean()

        info_text = (f"Close: ${last_price:.2f}\n"
                    f"SMA 20: ${sma_20_val:.2f}\n"
                    f"SMA 200: ${sma_200_val:.2f}\n"
                    f"Avg Volume: {avg_volume:,.0f}")
        if pattern_info:
            info_text = (f"PATTERN MATCH!\n"
                        f"Close: ${pattern_info['last_price']:.2f}\n"
                        f"SMA 20: ${pattern_info['sma_20']:.2f}\n"
                        f"SMA 200: ${pattern_info['sma_200']:.2f}\n"
                        f"Avg Volume: {pattern_info['avg_volume']:,.0f}")

        ax1.text(0.02, 0.98, info_text, transform=ax1.transAxes,
                fontsize=9, verticalalignment='top',
                bbox=dict(boxstyle='round',
                         facecolor='lightgreen' if pattern_info else 'wheat',
                         alpha=0.7))

        # Plot 2: Close price line chart with SMAs
        ax2.plot(df_last_day.index, df_last_day['Close'],
                label='Close Price', color='black', linewidth=1.5, alpha=0.8)
        ax2.plot(df_last_day.index, df_last_day['sma_20'],
                label='SMA 20', color='blue', linewidth=1.5, alpha=0.7)
        ax2.plot(df_last_day.index, df_last_day['sma_200'],
                label='SMA 200', color='red', linewidth=1.5, alpha=0.7)
        ax2.set_ylabel('Price ($)', fontsize=11)
        ax2.legend(loc='best', fontsize=9)
        ax2.grid(True, alpha=0.3)
        ax2.set_title('Price Line Chart', fontsize=11)

        # Plot 3: Volume
        colors = ['green' if close >= open_ else 'red'
                 for close, open_ in zip(df_last_day['Close'], df_last_day['Open'])]
        ax3.bar(df_last_day.index, df_last_day['Volume'],
               color=colors, alpha=0.6, width=0.0007)
        ax3.set_ylabel('Volume', fontsize=11)
        ax3.set_xlabel('Time', fontsize=11)
        ax3.grid(True, alpha=0.3)
        ax3.set_title('Volume', fontsize=11)

        # Format x-axis
        ax3.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
        ax3.xaxis.set_major_locator(mdates.HourLocator(interval=1))
        plt.setp(ax3.xaxis.get_majorticklabels(), rotation=45, ha='right')

        # Tight layout
        plt.tight_layout()

        # Save chart
        if pattern_info:
            filename = f"{output_dir}/{ticker}_PATTERN_MATCH.png"
        else:
            filename = f"{output_dir}/{ticker}_chart.png"
        plt.savefig(filename, dpi=150, bbox_inches='tight')
        plt.close()

        if pattern_info:
            print(f"  Chart saved: {filename} *** PATTERN MATCH ***")
        else:
            print(f"  Chart saved: {filename}")

    def save_all_scores(self, all_scores: List[Dict], filename: str = None):
        """Save scores for ALL scanned stocks to CSV file."""
        if not all_scores:
            print("No scores to save")
            return None

        # Set default filename based on market
        if filename is None:
            market_name = self.market_config.name.lower()
            filename = f"{market_name}_scores.csv"

        df = pd.DataFrame(all_scores)

        # Sort by pattern score (highest first)
        df = df.sort_values('pattern_score', ascending=False)

        # Select and order columns
        columns = [
            'ticker', 'pattern_score', 'pattern_found', 'breakthrough', 'breakthrough_direction',
            'breakthrough_pct', 'pattern_percentage', 'flatness_percentage', 'parallel_percentage',
            'sma200_flatness', 'sma200_movement_pct', 'continuous_hours',
            'last_price', 'sma_20', 'sma_200', 'avg_volume', 'details'
        ]
        # Only include columns that exist
        columns = [col for col in columns if col in df.columns]
        df = df[columns]

        # Save to CSV
        df.to_csv(filename, index=False)
        print(f"\n{'='*70}")
        print(f"ALL SCORES REPORT")
        print(f"{'='*70}")
        print(f"Saved {len(df)} stocks with scores to: {filename}")
        print(f"\nTop 15 scores:\n")
        print(df.head(15).to_string(index=False))

        # Show statistics
        print(f"\n{'='*70}")
        print(f"SCORE STATISTICS")
        print(f"{'='*70}")
        print(f"Average score: {df['pattern_score'].mean():.1f}")
        print(f"Median score: {df['pattern_score'].median():.1f}")
        print(f"Highest score: {df['pattern_score'].max():.1f} ({df.iloc[0]['ticker']})")
        print(f"Stocks with score > 50: {len(df[df['pattern_score'] > 50])}")
        print(f"Stocks with score > 30: {len(df[df['pattern_score'] > 30])}")
        print(f"Pattern matches (threshold met): {len(df[df['pattern_found'] == True])}")

        # Breakthrough statistics
        if 'breakthrough' in df.columns:
            breakthrough_count = len(df[df['breakthrough'] == True])
            print(f"\n{'='*70}")
            print(f"BREAKTHROUGH STATISTICS")
            print(f"{'='*70}")
            print(f"Stocks with breakthrough: {breakthrough_count}")
            if breakthrough_count > 0:
                breakthrough_stocks = df[df['breakthrough'] == True]
                up_count = len(breakthrough_stocks[breakthrough_stocks['breakthrough_direction'] == 'up'])
                down_count = len(breakthrough_stocks[breakthrough_stocks['breakthrough_direction'] == 'down'])
                print(f"  Breakthrough UP: {up_count}")
                print(f"  Breakthrough DOWN: {down_count}")
                print(f"  Average breakthrough: {breakthrough_stocks['breakthrough_pct'].mean():.2f}%")

        return df

    def create_top10_combined_chart(self, all_scores: List[Dict], output_file: str = None):
        """
        Create a single PNG showing the top 10 highest scoring stocks in a grid.

        Args:
            all_scores: List of all score dictionaries
            output_file: Filename for the combined chart
        """
        if not all_scores or len(all_scores) == 0:
            print("No scores available to create top 10 chart")
            return

        # Set default filename based on market
        if output_file is None:
            market_name = self.market_config.name.lower()
            output_file = f"charts/{market_name}/{market_name}_top10_combined.png"
            # Ensure directory exists
            Path(f"charts/{market_name}").mkdir(parents=True, exist_ok=True)

        # Sort by score and get top 10
        sorted_scores = sorted(all_scores, key=lambda x: x['pattern_score'], reverse=True)
        top10 = sorted_scores[:min(10, len(sorted_scores))]

        print(f"\n{'='*70}")
        print(f"Creating combined top 10 chart...")
        print(f"{'='*70}")

        # Create a 5x2 grid (5 rows, 2 columns)
        fig = plt.figure(figsize=(24, 30))
        gs = fig.add_gridspec(5, 2, hspace=0.4, wspace=0.3)

        for idx, score_info in enumerate(top10):
            ticker = score_info['ticker']
            score = score_info['pattern_score']

            print(f"  [{idx+1}/10] Adding {ticker} (score: {score})...")

            try:
                # Download data for this ticker
                df = self.download_intraday_data(ticker)
                if df is None or len(df) < 200:
                    continue

                # Detect pattern
                result_df = self.detector.detect_pattern(df)
                if result_df is None:
                    continue

                # Get last day data
                last_day = result_df.index[-1].date()
                df_last_day = result_df[result_df.index.date == last_day].copy()

                # Matplotlib converts timezone-aware datetimes to UTC for display
                # Strip timezone to display local times as-is
                if df_last_day.index.tz is not None:
                    df_last_day.index = df_last_day.index.tz_localize(None)

                # Calculate SMAs if not already there
                if 'sma_20' not in df_last_day.columns:
                    df_last_day['sma_20'] = df_last_day['Close'].rolling(window=20).mean()
                if 'sma_200' not in df_last_day.columns:
                    df_last_day['sma_200'] = df_last_day['Close'].rolling(window=200).mean()

                # Get company name
                company_name = self.get_company_name(ticker)

                # Calculate position in grid
                row = idx // 2
                col = idx % 2
                ax = fig.add_subplot(gs[row, col])

                # Plot price and SMAs
                ax.plot(df_last_day.index, df_last_day['Close'],
                       label='Price', color='black', linewidth=1.5, alpha=0.8)
                ax.plot(df_last_day.index, df_last_day['sma_20'],
                       label='SMA 20', color='blue', linewidth=1.5, alpha=0.7)
                ax.plot(df_last_day.index, df_last_day['sma_200'],
                       label='SMA 200', color='red', linewidth=1.5, alpha=0.7)

                # Formatting
                ax.set_title(f'#{idx+1}: {ticker} - {company_name}\n'
                            f'Score: {score:.1f} | SMA200 move: {score_info.get("sma200_movement_pct", 0):.3f}%',
                            fontsize=11, fontweight='bold')
                ax.legend(loc='best', fontsize=9)
                ax.grid(True, alpha=0.3)
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
                ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
                plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right', fontsize=8)
                ax.tick_params(axis='y', labelsize=8)

                # Add breakthrough indicator if present
                if score_info.get('breakthrough'):
                    direction = score_info.get('breakthrough_direction', 'unknown')
                    pct = score_info.get('breakthrough_pct', 0)
                    color = 'green' if direction == 'up' else 'red'
                    ax.text(0.02, 0.98, f'Breakthrough {direction.upper()}: {pct:.2f}%',
                           transform=ax.transAxes, fontsize=9, verticalalignment='top',
                           bbox=dict(boxstyle='round', facecolor=color, alpha=0.3))

            except Exception as e:
                print(f"  Warning: Could not add {ticker} to chart: {e}")
                continue

        # Overall title
        fig.suptitle('Top 10 Highest Scoring Stocks - Flat MA Pattern Scanner',
                    fontsize=18, fontweight='bold', y=0.995)

        # Save
        plt.savefig(output_file, dpi=150, bbox_inches='tight')
        plt.close()

        print(f"\n{'='*70}")
        print(f"Top 10 combined chart saved to: {output_file}")
        print(f"{'='*70}\n")

    def generate_report(self, results: List[Dict], filename: str = None):
        """Generate a CSV report of detected patterns only."""
        if not results:
            print("\nNo pattern matches found")
            return None

        # Set default filename based on market
        if filename is None:
            market_name = self.market_config.name.lower()
            filename = f"{market_name}_pattern_matches.csv"

        df = pd.DataFrame(results)

        # Sort by pattern score
        df = df.sort_values('pattern_score', ascending=False)

        # Select and order columns
        columns = [
            'ticker', 'pattern_score', 'breakthrough', 'breakthrough_direction', 'breakthrough_pct',
            'pattern_percentage', 'flatness_percentage', 'parallel_percentage',
            'sma200_flatness', 'continuous_hours', 'last_price', 'sma_20', 'sma_200',
            'avg_volume', 'timestamp', 'details'
        ]
        # Only include columns that exist
        columns = [col for col in columns if col in df.columns]
        df = df[columns]

        # Save to CSV
        df.to_csv(filename, index=False)
        print(f"\n{'='*70}")
        print(f"PATTERN MATCHES REPORT")
        print(f"{'='*70}")
        print(f"\nFound {len(df)} pattern matches:\n")
        print(df.to_string(index=False))
        print(f"\nFull report saved to: {filename}")

        return df


def main():
    """Main execution function."""

    # Interactive market selection
    print("="*70)
    print("FLAT MA PATTERN SCANNER - Market Selection")
    print("="*70)
    print("\nSelect the market to scan:")
    print("1. US (S&P 500)")
    print("2. Denmark (OMX Copenhagen)")
    print("3. Sweden (OMX Stockholm)")
    print()

    while True:
        choice = input("Enter your choice (1-3): ").strip()
        if choice in ['1', '2', '3']:
            break
        print("Invalid choice. Please enter 1, 2, or 3.")

    # Set up market configuration
    if choice == '1':
        market_config = MarketConfig.get_us_market()
    elif choice == '2':
        market_config = MarketConfig.get_denmark_market()
    else:  # choice == '3'
        market_config = MarketConfig.get_sweden_market()

    print(f"\n{'='*70}")
    print(f"Selected Market: {market_config.name}")
    print(f"{'='*70}\n")

    # Initialize detector with parameters
    detector = FlatMAPatternDetector(
        flatness_threshold=0.002,  # 0.2% - STRICT for truly flat lines
        parallel_threshold=0.002,   # 0.2% - STRICT for parallel lines
        min_hours=2.0,              # 2 hours before close
        min_volume=market_config.min_volume  # Use market-specific min volume
    )

    # Initialize scanner with market config
    scanner = StockScanner(detector, market_config)

    # Ask if user wants to do a test run
    print("Do you want to:")
    print("1. Test run (first 5 stocks)")
    print("2. Full scan (all stocks)")
    test_choice = input("Enter your choice (1-2): ").strip()

    max_stocks = 5 if test_choice == '1' else None

    # Scan stocks (charts_dir=None will auto-create market-specific subdirectories)
    results, all_scores = scanner.scan_all(
        verbose=True,
        delay=0.05,
        max_stocks=max_stocks,
        create_charts=True
    )

    # Save ALL scores (every stock scanned) with market-specific filenames
    if all_scores:
        scanner.save_all_scores(all_scores)  # Uses default market-based filename
        scanner.create_top10_combined_chart(all_scores)  # Uses default market-based filename

    # Generate report for pattern matches only
    if results:
        scanner.generate_report(results)  # Uses default market-based filename
    else:
        market_name = market_config.name.lower()
        print(f"\nNo pattern matches found (but check {market_name}_scores.csv for individual scores)")


if __name__ == "__main__":
    main()
