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

UNIVERSES: dict[str, Universe] = {
    "us_large": Universe(
        "us_large", "US large caps across all sectors", "SPY", _US, "USD"),
    "asx": Universe(
        "asx", "ASX large and mid caps, including the guide's ASX picks",
        "STW.AX", _ASX, "AUD"),
    "book": Universe(
        "book", "Every listed company named in the Livewire 2026 guide",
        "SPY", _BOOK, "mixed"),
}

# Market proxies used by the regime model.
MARKET_PROXIES = {
    "us": {"equity": "SPY", "commodity": "DBC", "small": "IWM", "large": "SPY"},
    "asx": {"equity": "STW.AX", "commodity": "DBC", "small": "ISO.AX", "large": "STW.AX"},
}


def get_universe(name: str) -> Universe:
    try:
        return UNIVERSES[name]
    except KeyError as exc:
        raise SystemExit(f"Unknown universe '{name}'. Choose from: {', '.join(UNIVERSES)}") from exc
