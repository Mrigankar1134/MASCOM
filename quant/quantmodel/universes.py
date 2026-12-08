"""Stock universes, benchmarks and GICS-style sectors.

Sectors are hard-coded so the sector cap (diversification) works without a
network call. Universes are *current* constituents, which means any backtest
over them carries survivorship bias; RESULTS.md says so explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Universe:
    name: str
    description: str
    benchmark: str
    sectors: dict[str, str] = field(default_factory=dict)
    currency: str = "USD"
    market: str = "us"                     # key into MARKET_PROXIES (regime inputs)
    cost_bps: float | None = None          # default trading cost if not given on the CLI
    clean_prices: bool = False             # repair bad ticks and unadjusted demergers
    final_weights: dict[str, float] | None = None   # live-ranking blend override

    @property
    def tickers(self) -> list[str]:
        return list(self.sectors)


_US = {
    # Information Technology
    "AAPL": "Tech", "MSFT": "Tech", "NVDA": "Tech", "AVGO": "Tech", "ORCL": "Tech",
    "CSCO": "Tech", "ADBE": "Tech", "CRM": "Tech", "ACN": "Tech", "TXN": "Tech",
    "QCOM": "Tech", "AMD": "Tech", "INTU": "Tech", "IBM": "Tech",
    # Communication
    "GOOGL": "Comms", "META": "Comms", "NFLX": "Comms", "DIS": "Comms", "VZ": "Comms",
    # Consumer discretionary
    "AMZN": "ConsDisc", "HD": "ConsDisc", "MCD": "ConsDisc", "NKE": "ConsDisc",
    "LOW": "ConsDisc", "SBUX": "ConsDisc", "TJX": "ConsDisc",
    # Consumer staples
    "PG": "Staples", "KO": "Staples", "PEP": "Staples", "COST": "Staples",
    "WMT": "Staples", "PM": "Staples",
    # Financials
    "JPM": "Financials", "BAC": "Financials", "GS": "Financials", "V": "Financials",
    "MA": "Financials", "BRK-B": "Financials", "SPGI": "Financials",
    "BLK": "Financials", "SCHW": "Financials",
    # Health care
    "UNH": "Health", "JNJ": "Health", "MRK": "Health", "ABBV": "Health",
    "TMO": "Health", "ABT": "Health", "DHR": "Health", "AMGN": "Health",
    "MDT": "Health", "LLY": "Health",
    # Industrials
    "HON": "Industrials", "UNP": "Industrials", "CAT": "Industrials",
    "GE": "Industrials", "DE": "Industrials", "RTX": "Industrials",
    "LMT": "Industrials", "MMM": "Industrials",
    # Energy
    "XOM": "Energy", "CVX": "Energy", "COP": "Energy",
    # Materials / utilities / real estate
    "LIN": "Materials", "FCX": "Materials", "NEM": "Materials",
    "NEE": "Utilities", "DUK": "Utilities", "SO": "Utilities",
    "PLD": "RealEstate", "AMT": "RealEstate",
}

_ASX = {
    # Banks and financials (book p7: banks + miners ~55% of the ASX)
    "CBA.AX": "Financials", "WBC.AX": "Financials", "NAB.AX": "Financials",
    "ANZ.AX": "Financials", "MQG.AX": "Financials", "QBE.AX": "Financials",
    "SUN.AX": "Financials", "IAG.AX": "Financials", "ASX.AX": "Financials",
    "CNI.AX": "Financials",
    # Materials / resources
    "BHP.AX": "Materials", "RIO.AX": "Materials", "FMG.AX": "Materials",
    "S32.AX": "Materials", "MIN.AX": "Materials", "NST.AX": "Materials",
    "EVN.AX": "Materials", "PLS.AX": "Materials", "LYC.AX": "Materials",
    "IGO.AX": "Materials", "CSC.AX": "Materials", "DVP.AX": "Materials",
    # Energy
    "WDS.AX": "Energy", "STO.AX": "Energy", "ORG.AX": "Energy",
    # Health care
    "CSL.AX": "Health", "COH.AX": "Health", "SHL.AX": "Health",
    # Consumer / retail
    "WES.AX": "ConsDisc", "JBH.AX": "ConsDisc", "ALL.AX": "ConsDisc",
    "BBN.AX": "ConsDisc", "WOW.AX": "Staples", "COL.AX": "Staples",
    "TWE.AX": "Staples",
    # Communication / tech
    "TLS.AX": "Comms", "REA.AX": "Comms", "CAR.AX": "Comms", "SEK.AX": "Comms",
    "XRO.AX": "Tech", "CPU.AX": "Tech", "WTC.AX": "Tech",
    # Industrials / infrastructure / property
    "TCL.AX": "Industrials", "AIA.AX": "Industrials", "IMD.AX": "Industrials",
    "BXB.AX": "Industrials", "QAN.AX": "Industrials", "CNU.AX": "Comms",
    "GMG.AX": "RealEstate", "SCG.AX": "RealEstate", "SGP.AX": "RealEstate",
}

# Every listed security the guide names, across markets, for analysis only
# (mixed currencies, so it is not used for backtesting).
_BOOK = {
    "WBC.AX": "Financials",   # p11 Plato: pick of the Big Four
    "CNI.AX": "Financials",   # p14 Yarra: Centuria Capital
    "BBN.AX": "ConsDisc",     # p14 Yarra: Baby Bunting
    "CSC.AX": "Materials",    # p14 Yarra: Capstone Copper
    "IMD.AX": "Industrials",  # p14 Yarra: Imdex
    "AIA.AX": "Industrials",  # p15 Yarra: Auckland Airport
    "CNU.AX": "Comms",        # p15 Yarra: Chorus
    "DVP.AX": "Materials",    # p29 Janus Henderson: Develop Global
    "BEPC": "Utilities",      # p18 ClearBridge: Brookfield Renewable
    "SSE.L": "Utilities",     # p26 Resolution: SSE
    "FOM.TO": "Materials",    # p29 Janus Henderson: Foran Mining
    "2259.HK": "Materials",   # p35 Fidelity: Zijin Gold International
    "3606.HK": "ConsDisc",    # p36 Fidelity: Fuyao Glass
    "0700.HK": "Comms",       # p35 Fidelity: Tencent
    "DRO.AX": "Industrials",  # p7 CommSec watchlist: DroneShield
    "PLS.AX": "Materials",    # p7 CommSec watchlist: Pilbara Minerals
    "CSL.AX": "Health",       # p7 CommSec watchlist / core holding
    "BHP.AX": "Materials",    # p8 core holding
    "WDS.AX": "Energy",       # p8 core holding
    "WES.AX": "ConsDisc",     # p8 core holding
    "TLS.AX": "Comms",        # p8 core holding
    "CBA.AX": "Financials",   # p11 "CBA's recent share-price wobble"
}

# NSE: NIFTY 50 members (as published in late 2025) plus liquid NIFTY Next 50
# names. Refresh from niftyindices.com when the index is reconstituted.
_INDIA = {
    # Financials (banks, NBFCs, insurers)
    "HDFCBANK.NS": "Financials", "ICICIBANK.NS": "Financials", "SBIN.NS": "Financials",
    "KOTAKBANK.NS": "Financials", "AXISBANK.NS": "Financials", "INDUSINDBK.NS": "Financials",
    "BANKBARODA.NS": "Financials", "PNB.NS": "Financials", "BAJFINANCE.NS": "Financials",
    "BAJAJFINSV.NS": "Financials", "SHRIRAMFIN.NS": "Financials", "CHOLAFIN.NS": "Financials",
    "JIOFIN.NS": "Financials", "HDFCLIFE.NS": "Financials", "SBILIFE.NS": "Financials",
    "ICICIGI.NS": "Financials",
    # Information technology
    "TCS.NS": "Tech", "INFY.NS": "Tech", "HCLTECH.NS": "Tech", "WIPRO.NS": "Tech",
    "TECHM.NS": "Tech", "LTM.NS": "Tech",   # LTIMindtree (L&T Infotech series)
    # Energy and utilities
    "RELIANCE.NS": "Energy", "ONGC.NS": "Energy", "COALINDIA.NS": "Energy",
    "BPCL.NS": "Energy", "IOC.NS": "Energy", "GAIL.NS": "Energy",
    "NTPC.NS": "Utilities", "POWERGRID.NS": "Utilities", "TATAPOWER.NS": "Utilities",
    # Consumer staples
    "HINDUNILVR.NS": "Staples", "ITC.NS": "Staples", "NESTLEIND.NS": "Staples",
    "BRITANNIA.NS": "Staples", "TATACONSUM.NS": "Staples", "DABUR.NS": "Staples",
    "GODREJCP.NS": "Staples",
    # Consumer discretionary (autos, retail, durables)
    "MARUTI.NS": "ConsDisc", "M&M.NS": "ConsDisc", "TMPV.NS": "ConsDisc",
    "BAJAJ-AUTO.NS": "ConsDisc", "EICHERMOT.NS": "ConsDisc", "HEROMOTOCO.NS": "ConsDisc",
    "TVSMOTOR.NS": "ConsDisc", "TITAN.NS": "ConsDisc", "TRENT.NS": "ConsDisc",
    "DMART.NS": "ConsDisc", "ASIANPAINT.NS": "ConsDisc", "ETERNAL.NS": "ConsDisc",
    "HAVELLS.NS": "ConsDisc",
    # Health care
    "SUNPHARMA.NS": "Health", "DRREDDY.NS": "Health", "CIPLA.NS": "Health",
    "DIVISLAB.NS": "Health", "APOLLOHOSP.NS": "Health", "MAXHEALTH.NS": "Health",
    # Materials
    "TATASTEEL.NS": "Materials", "JSWSTEEL.NS": "Materials", "HINDALCO.NS": "Materials",
    "VEDL.NS": "Materials", "ULTRACEMCO.NS": "Materials", "GRASIM.NS": "Materials",
    "AMBUJACEM.NS": "Materials", "PIDILITIND.NS": "Materials",
    # Industrials
    "LT.NS": "Industrials", "BEL.NS": "Industrials", "HAL.NS": "Industrials",
    "SIEMENS.NS": "Industrials", "ADANIPORTS.NS": "Industrials", "ADANIENT.NS": "Industrials",
    "INDIGO.NS": "Industrials", "DLF.NS": "Industrials",
    # Communication
    "BHARTIARTL.NS": "Comms",
}

# Indian live-ranking blend: quality gets more weight than elsewhere because
# the Indian evidence for it is the strongest of any factor (Jacob, Pradeep &
# Varma, IIMA WP 2022-11-01: four-factor alpha 0.92%/month, long-only 0.69%).
INDIA_FINAL_WEIGHTS = {"price": 0.45, "quality": 0.30, "value": 0.15, "growth": 0.10}

# The wide Indian universe: the 74 large caps plus liquid F&O names (matching the
# intraday universe). Sectors for the added names are assigned by hand; DLF moves
# to RealEstate so property developers form one group.
_INDIA_WIDE = {**_INDIA, "DLF.NS": "RealEstate"}
_INDIA_WIDE.update({f"{t}.NS": 'Industrials' for t in 'ABB ASHOKLEY ASTRAL BDL BHARATFORG BHEL CGPOWER CONCOR CUMMINSIND DELHIVERY GMRAIRPORT MAZDOCK POLYCAB SUPREMEIND SUZLON TIINDIA'.split()})
_INDIA_WIDE.update({f"{t}.NS": 'Utilities' for t in 'ADANIENSOL ADANIGREEN ADANIPOWER IGL JSWENERGY NHPC TORNTPOWER'.split()})
_INDIA_WIDE.update({f"{t}.NS": 'Health' for t in 'ALKEM AUROPHARMA BIOCON GLENMARK LAURUSLABS LUPIN TORNTPHARM ZYDUSLIFE'.split()})
_INDIA_WIDE.update({f"{t}.NS": 'Financials' for t in 'ANGELONE AUBANK BANDHANBNK BANKINDIA BSE CANBK CDSL FEDERALBNK HDFCAMC HUDCO ICICIPRULI IDFCFIRSTB IEX IRFC IREDA LICHSGFIN LTF MANAPPURAM MFSL MUTHOOTFIN PAYTM PFC POLICYBZR RECLTD SBICARD UNIONBANK YESBANK'.split()})
_INDIA_WIDE.update({f"{t}.NS": 'ConsDisc' for t in 'APOLLOTYRE BALKRISIND BOSCHLTD EXIDEIND INDHOTEL IRCTC JUBLFOOD KALYANKJIL MOTHERSON MRF NYKAA PAGEIND SONACOMS UNOMINDA VOLTAS'.split()})
_INDIA_WIDE.update({f"{t}.NS": 'Staples' for t in 'COLPAL MARICO VBL'.split()})
_INDIA_WIDE.update({f"{t}.NS": 'Tech' for t in 'COFORGE DIXON KPITTECH MPHASIS OFSS PERSISTENT TATAELXSI TATATECH'.split()})
_INDIA_WIDE.update({f"{t}.NS": 'Materials' for t in 'DALBHARAT DEEPAKNTR HINDZINC JINDALSTEL NATIONALUM NMDC PIIND SAIL SHREECEM SOLARINDS SRF TATACHEM UPL'.split()})
_INDIA_WIDE.update({f"{t}.NS": 'Energy' for t in 'HINDPETRO OIL PETRONET'.split()})
_INDIA_WIDE.update({f"{t}.NS": 'Comms' for t in 'IDEA INDUSTOWER NAUKRI TATACOMM'.split()})
_INDIA_WIDE.update({f"{t}.NS": 'RealEstate' for t in 'GODREJPROP LODHA OBEROIRLTY PHOENIXLTD PRESTIGE'.split()})

UNIVERSES: dict[str, Universe] = {
    "us_large": Universe(
        "us_large", "US large caps across all sectors", "SPY", _US, "USD"),
    "asx": Universe(
        "asx", "ASX large and mid caps, including the guide's ASX picks",
        "STW.AX", _ASX, "AUD"),
    "book": Universe(
        "book", "Every listed company named in the Livewire 2026 guide",
        "SPY", _BOOK, "mixed"),
    "india": Universe(
        "india", "NSE large caps: NIFTY 50 plus liquid NIFTY Next 50 names",
        # Nippon India NIFTY BeES: an investable NIFTY 50 ETF whose adjusted
        # price includes dividends (^NSEI is a price index and omits ~1%/yr).
        "NIFTYBEES.NS", _INDIA, "INR", market="india",
        # STT 0.1% on delivery buys and sells, stamp duty 0.015% on buys,
        # exchange and SEBI fees, GST, plus spread and impact: about 20 bps
        # per unit of one-way turnover for large caps at a discount broker.
        cost_bps=20.0, clean_prices=True, final_weights=INDIA_FINAL_WEIGHTS),
    "india_wide": Universe(
        "india_wide", "About 185 liquid NSE stocks: the 74 large caps plus liquid F&O names "
        "(today's list: survivorship applies; sectors assigned by hand for the added names)",
        "NIFTYBEES.NS", _INDIA_WIDE, "INR", market="india",
        cost_bps=20.0, clean_prices=True, final_weights=INDIA_FINAL_WEIGHTS),
}

# Market proxies used by the regime model.
MARKET_PROXIES = {
    "us": {"equity": "SPY", "commodity": "DBC", "small": "IWM", "large": "SPY"},
    "asx": {"equity": "STW.AX", "commodity": "DBC", "small": "ISO.AX", "large": "STW.AX"},
    # India: NIFTY Midcap 50 vs NIFTY 50 for the size tilt, NIFTY Metal as the
    # resources proxy (both in INR), India VIX and USD/INR for regime stress.
    "india": {"equity": "NIFTYBEES.NS", "commodity": "^CNXMETAL", "small": "^NSEMDCP50",
              "large": "^NSEI", "vix": "^INDIAVIX", "fx": "INR=X"},
}

# Regime inputs that are extra signals rather than price proxies.
REGIME_EXTRAS = ("vix", "fx")


def get_universe(name: str) -> Universe:
    try:
        return UNIVERSES[name]
    except KeyError as exc:
        raise SystemExit(f"Unknown universe '{name}'. Choose from: {', '.join(UNIVERSES)}") from exc
