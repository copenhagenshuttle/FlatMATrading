"""
Danish stock tickers from NordNet account.
These are the actual tradeable stocks available in the NordNet platform.
"""

# Raw ticker list from NordNet (as displayed in the platform)
NORDNET_TICKERS_RAW = [
    "MAERSK A",
    "MAERSK B",
    "AAB",
    "AGAT",
    "AGF B",
    "AGILC",
    "ALEFRM",
    "ALK B",
    "ALMB",
    "AMBU B",
    "AQP",
    "ASTK",
    "ATLA DKK",
    "AUDNTS",
    "BACTIQ",
    "BO",
    "BAVA",
    "BETCO DKK",
    "BIOPOR",
    "BOOZT DKK",
    "BRAINP",
    "KLEE B",
    "AOJ B",
    "BIF",
    "CARL A",
    "CARL B",
    "CBRAIN",
    "CEMAT",
    "CESSA",
    "CHEMM",
    "COLO B",
    "COLUM",
    "CPHCAP PREF32",
    "CPHCAP ST",
    "CURAS",
    "DNORD",
    "DANCAN",
    "DAC",
    "DAB",
    "DANSKE",
    "DANT",
    "DATA",
    "DEMANT",
    "OKEAC",
    "DFDS",
    "DJUR",
    "DONKEY",
    "DSV",
    "EGNETY",
    "EMBLA",
    "ESG",
    "ERRIA",
    "FED",
    "FASTPC",
    "FFARMS",
    "FLS",
    "FLUG B",
    "FOM",
    "FREETR",
    "FYNBK",
    "FOBANK",
    "GABR",
    "GMAB",
    "GERHSP",
    "GJ",
    "GN",
    "GREENM",
    "GRLA",
    "GUBRA",
    "GYLD A",
    "GYLD B",
    "HLUN A",
    "HLUN B",
    "HH",
    "HARB B",
    "HOVE",
    "HRC",
    "HUSCO",
    "HVID",
    "IMPERO",
    "ISS",
    "JDAN",
    "JYSK",
    "KONSOL",
    "KRE",
    "KBHL",
    "LEDIBOND",
    "LOLB",
    "LUXOR B",
    "LASP",
    "MATAS",
    "MDUNDO",
    "MONSO",
    "MOVINN",
    "MTHH",
    "MNBA",
    "NETC",
    "NEWCAP",
    "NEXCOM",
    "NLFSK",
    "NKT",
    "NNIT",
    "NDA DK",
    "NRDF",
    "NORTHM",
    "NOVO B",
    "NSIS B",
    "NTG",
    "NTR B",
    "PNDORA",
    "PFINV",
    "PARKST A",
    "PARKEN",
    "PAAL B",
    "PEG",
    "PRIMOF",
    "QINTER",
    "RIAS B",
    "RILBA",
    "RISK",
    "RBLN B",
    "ROCK A",
    "ROCK B",
    "ROV",
    "RBREW",
    "RTX",
    "SAMPO DKK",
    "SIG",
    "SMSMED",
    "STG",
    "SCHO",
    "SHAPE",
    "SKAKO",
    "SKJE",
    "SOLAR B",
    "SPG",
    "SPKSJF",
    "STENO",
    "STRINV",
    "STRAP",
    "SWISS",
    "SYDB",
    "TCM",
    "TIV",
    "TRMD A",
    "TRIFOR",
    "TGAMES",
    "TRYG",
    "UIE",
    "UNLGRP",
    "VWS",
    "VJBA",
    "VIRO",
    "WMA",
    "WIRTEK",
    "ZEAL",
    "ORSTED",
]


def get_yfinance_tickers():
    """
    Convert NordNet ticker format to yfinance format for Copenhagen Stock Exchange.

    Rules:
    1. Most Danish stocks need .CO suffix for yfinance
    2. Remove spaces and replace with hyphens
    3. Handle special cases (DKK suffix, etc.)

    Returns:
        list: Tickers formatted for yfinance
    """
    yfinance_tickers = []

    for ticker in NORDNET_TICKERS_RAW:
        # Skip special preference shares and complex instruments for now
        if "PREF" in ticker or "ST" in ticker.upper() and ticker.endswith(" ST"):
            continue

        # Remove " DKK" suffix if present (these are typically foreign stocks quoted in DKK)
        if ticker.endswith(" DKK"):
            ticker = ticker.replace(" DKK", "")

        # Replace spaces with hyphens (e.g., "MAERSK A" -> "MAERSK-A")
        ticker_formatted = ticker.replace(" ", "-")

        # Add .CO suffix for Copenhagen Stock Exchange
        ticker_yfinance = f"{ticker_formatted}.CO"

        yfinance_tickers.append(ticker_yfinance)

    return yfinance_tickers


if __name__ == "__main__":
    tickers = get_yfinance_tickers()
    print(f"Total NordNet Danish tickers: {len(NORDNET_TICKERS_RAW)}")
    print(f"Tickers formatted for yfinance: {len(tickers)}")
    print(f"\nFirst 20 tickers:")
    for ticker in tickers[:20]:
        print(f"  {ticker}")
