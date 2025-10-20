"""
Simple stock SMA viewer - creates candlestick charts for any stock to visualize price and SMAs
"""

import pandas as pd
import yfinance as yf
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
from pathlib import Path
from datetime import datetime


def plot_stock_sma(ticker: str, output_dir: str = "charts"):
    """
    Create a chart showing price and SMA curves for any stock.

    Args:
        ticker: Stock ticker symbol
        output_dir: Directory to save charts
    """
    print(f"Downloading data for {ticker}...")

    # Download 2-minute data for last 5 days
    stock = yf.Ticker(ticker)
    df = stock.history(period="5d", interval="2m")

    if df.empty:
        print(f"No data available for {ticker}")
        return

    # Filter to regular market hours
    df = df.between_time('09:30', '16:00')

    # Get only the last trading day
    last_day = df.index[-1].date()
    df_last_day = df[df.index.date == last_day].copy()

    # Calculate SMAs
    df_last_day['sma_20'] = df_last_day['Close'].rolling(window=20, min_periods=20).mean()
    df_last_day['sma_200'] = df_last_day['Close'].rolling(window=200, min_periods=200).mean()

    # Create output directory
    Path(output_dir).mkdir(exist_ok=True)

    # Create figure with 3 subplots
    fig = plt.figure(figsize=(16, 12))
    gs = fig.add_gridspec(3, 1, height_ratios=[2, 1, 1], hspace=0.3)
    ax1 = fig.add_subplot(gs[0])
    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    ax3 = fig.add_subplot(gs[2], sharex=ax1)

    fig.suptitle(f'{ticker} - Price and Moving Averages\n{last_day}',
                fontsize=14, fontweight='bold')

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

    ax1.set_ylabel('Price ($)', fontsize=11)
    ax1.legend(loc='best', fontsize=10)
    ax1.grid(True, alpha=0.3)
    ax1.set_title('Candlesticks and Moving Averages (2-minute bars)', fontsize=12)

    # Add price info
    last_price = df_last_day['Close'].iloc[-1]
    sma_20_val = df_last_day['sma_20'].iloc[-1] if not pd.isna(df_last_day['sma_20'].iloc[-1]) else 0
    sma_200_val = df_last_day['sma_200'].iloc[-1] if not pd.isna(df_last_day['sma_200'].iloc[-1]) else 0
    avg_volume = df_last_day['Volume'].mean()

    info_text = (f"Close: ${last_price:.2f}\n"
                f"SMA 20: ${sma_20_val:.2f}\n"
                f"SMA 200: ${sma_200_val:.2f}\n"
                f"Avg Volume: {avg_volume:,.0f}")
    ax1.text(0.02, 0.98, info_text, transform=ax1.transAxes,
            fontsize=9, verticalalignment='top',
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.7))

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
    filename = f"{output_dir}/{ticker}_sma_chart.png"
    plt.savefig(filename, dpi=150, bbox_inches='tight')
    plt.close()

    print(f"Chart saved: {filename}")


if __name__ == "__main__":
    # Create charts for some popular stocks
    tickers = ['AAPL', 'MSFT', 'GOOGL', 'TSLA', 'NVDA', 'META', 'AMZN']

    print("Creating SMA charts for popular stocks...")
    print(f"Charts will be saved to: charts/\n")

    for ticker in tickers:
        try:
            plot_stock_sma(ticker)
        except Exception as e:
            print(f"Error creating chart for {ticker}: {e}")

    print("\nDone! Check the 'charts' folder for the PNG files.")
