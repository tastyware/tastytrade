from tastytrade.session import Session
from tastytrade.utils import TastytradeData


class SymbolData(TastytradeData):
    """
    Dataclass holding search results for an individual item.
    """

    symbol: str
    description: str


async def symbol_search(session: Session, symbol: str) -> list[SymbolData]:
    """
    Performs a symbol search using the Tastytrade API and returns a
    list of symbols that are similar to the given search phrase.

    :param session: active user session to use
    :param symbol: search phrase
    """
    symbol = symbol.replace("/", "%2F")
    data = await session._get(f"/symbols/search/{symbol}")
    return [SymbolData(**i) for i in data["items"]]
