"""
Swedish stock tickers - 200 most traded stocks.
Curated list provided by user.
"""

# Raw ticker list (as displayed in trading platform)
SWEDISH_TICKERS_RAW = [
    "SAND",
    "VOLV B",
    "SAAB B",
    "INVE B",
    "AZN",
    "ASSA B",
    "ERIC B",
    "BOL",
    "ESSITY B",
    "ATCO A",
    "EPI A",
    "SKF B",
    "SHB A",
    "LUG",
    "HM B",
    "SWED A",
    "EQT",
    "SEB A",
    "EVO",
    "HEXA B",
    "ALFA",
    "NIBE B",
    "TEL2 B",
    "ABB",
    "AAK",
    "NDA SE",
    "TELIA",
    "SOBI",
    "SKA B",
    "SSAB B",
    "TREL B",
    "ATCO B",
    "GETI B",
    "EPI B",
    "KINV B",
    "VOLCAR B",
    "INDU C",
    "SSAB A",
    "SCA B",
    "INT",
    "SINCH",
    "INVE A",
    "LIFCO B",
    "ALIV SDB",
    "INDT",
    "STE R",
    "DYVOX",
    "MTG B",
    "AZA",
    "ELUX B",
    "HOLM B",
    "VSURE",
    "BEIJ B",
    "MILDEF",
    "CAST",
    "EMBRAC B",
    "SECU B",
    "ADDT B",
    "OEM B",
    "BALD B",
    "PLEJD",
    "LUMI",
    "VIT B",
    "XVIVO",
    "HUSQ B",
    "SAGA B",
    "NCC B",
    "SBB B",
    "AFRY",
    "FABG",
    "HEM",
    "IVSO",
    "THULE",
    "LUND B",
    "MTRS",
    "LOOMIS",
    "AXFO",
    "ATT",
    "RVRC",
    "BONEX",
    "EPRO B",
    "SAVE",
    "DOM",
    "LAGR B",
    "LATO B",
    "BETS B",
    "EKTA B",
    "INDU A",
    "RAY B",
    "NOBA",
    "PNDX B",
    "KARNEL B",
    "KAR",
    "VOLV A",
    "CATE",
    "ACAD",
    "HPOL B",
    "SECT B",
    "CAMX",
    "SANION",
    "PEAB B",
    "WALL B",
    "HTRO",
    "ALLEI",
    "SWEC B",
    "NP3",
    "BRAV",
    "TEQ",
    "SVEAF",
    "AMBEA",
    "CIBUS",
    "INTRUM",
    "BIOA B",
    "NEWA B",
    "STOR B",
    "WIHL",
    "MMGR B",
    "MYCR",
    "ASKER",
    "RATO B",
    "VITR",
    "BILL",
    "8TRA",
    "YUBICO",
    "TRUE B",
    "BUFAB",
    "HNSA",
    "IPCO",
    "ASMDEE B",
    "HUFV A",
    "JM",
    "SHOT",
    "AQ",
    "XBRANE",
    "COOR",
    "ROKO B",
    "SHB B",
    "SDIP B",
    "LIAB",
    "ASTOR",
    "MIPS",
    "CLAS B",
    "DUST",
    "FLAT B",
    "BIOG B",
    "STORY B",
    "INWI",
    "ANOD B",
    "NOTE",
    "HACK",
    "APOTEA",
    "CRNO B",
    "ITECH",
    "MCOV B",
    "SUS",
    "CS",
    "VPLAY B",
    "DIOS",
    "OVZON",
    "VISC",
    "DICOT",
    "MER",
    "NORION",
    "ARJO B",
    "MEKO",
    "HANZA",
    "SKIS B",
    "LIME",
    "BURE",
    "RESURS",
    "ALIF B",
    "NYF",
    "HMS",
    "ONCO",
    "CORE B",
    "CLA B",
    "NELLY",
    "SEYE",
    "NCAB",
    "VBG B",
    "SYNSAM",
    "BEIA B",
    "CARA",
    "INTEG B",
    "BILI A",
    "CINT",
    "INSTAL",
    "PLAZ B",
    "HOFI",
    "RUSTA",
    "SECARE",
    "DMXSE SDB",
    "LOGI B",
    "META",
    "CRED A",
    "NOLA B",
    "TFBANK",
    "SNM",
    "TROAX",
]


def get_yfinance_tickers():
    """
    Convert Swedish ticker format to yfinance format for Stockholm Stock Exchange.

    Rules:
    1. Most Swedish stocks need .ST suffix for yfinance
    2. Replace spaces with hyphens
    3. Handle special cases (SDB suffix, international stocks, etc.)

    Returns:
        list: Tickers formatted for yfinance
    """
    yfinance_tickers = []

    # Special cases that don't use .ST suffix or need special handling
    skip_tickers = {
        "AZN",      # AstraZeneca - listed on multiple exchanges, use main listing
        "ABB",      # ABB Ltd - Swiss company
        "LUG",      # Lundin Gold - Canadian
        "LUMI",     # Lundin Mining - Canadian
        "IPCO",     # International Petroleum - Canadian
        "MER",      # Meren Energy - Canadian
        "SNM",      # ShaMaran Petroleum - Canadian
        "CS",       # CoinShares - Jersey listing
        "8TRA",     # TRATON - German
    }

    for ticker in SWEDISH_TICKERS_RAW:
        # Skip special international stocks that don't trade on Stockholm exchange
        if ticker in skip_tickers:
            continue

        # Handle special SDB (Swedish Depository Receipt) tickers
        if "SDB" in ticker:
            # These are special receipts, may have data issues
            # Format: remove SDB and add .ST
            ticker_clean = ticker.replace(" SDB", "")
            ticker_formatted = ticker_clean.replace(" ", "-")
            ticker_yfinance = f"{ticker_formatted}.ST"
        else:
            # Replace spaces with hyphens (e.g., "VOLV B" -> "VOLV-B")
            ticker_formatted = ticker.replace(" ", "-")
            # Add .ST suffix for Stockholm Stock Exchange
            ticker_yfinance = f"{ticker_formatted}.ST"

        yfinance_tickers.append(ticker_yfinance)

    return yfinance_tickers


if __name__ == "__main__":
    tickers = get_yfinance_tickers()
    print(f"Total Swedish tickers: {len(SWEDISH_TICKERS_RAW)}")
    print(f"Tickers formatted for yfinance: {len(tickers)}")
    print(f"\nFirst 20 tickers:")
    for ticker in tickers[:20]:
        print(f"  {ticker}")
    print(f"\nLast 10 tickers:")
    for ticker in tickers[-10:]:
        print(f"  {ticker}")
