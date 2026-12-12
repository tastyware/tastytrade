from datetime import UTC, date, datetime
from decimal import Decimal, localcontext
from typing import Any

import pytest

from tastytrade import Session
from tastytrade.instruments import (
    Cryptocurrency,
    Equity,
    Future,
    FutureOption,
    FutureOptionProduct,
    FutureProduct,
    NestedFutureOptionChain,
    NestedOptionChain,
    Option,
    OptionType,
    Warrant,
    get_future_option_chain,
    get_option_chain,
    get_quantity_decimal_precisions,
)
from tastytrade.order import InstrumentType

pytestmark = pytest.mark.anyio


async def test_get_cryptocurrency(session: Session):
    await Cryptocurrency.get(session, "ETH/USD")


async def test_get_cryptocurrencies(session: Session):
    await Cryptocurrency.get(session)


async def test_get_active_equities(session: Session):
    await Equity.get_active_equities(session, page_offset=0)


async def test_get_equities(session: Session):
    await Equity.get(session, ["AAPL", "SPY"])


async def test_get_equity(session: Session):
    await Equity.get(session, "AAPL")


async def test_get_futures(session: Session):
    futures = await Future.get(session, product_codes=["ES"])
    assert futures != []
    await Future.get(session, futures[0].symbol)


async def test_get_future_product(session: Session):
    await FutureProduct.get(session, "ZN")


async def test_get_future_option_product(session: Session):
    await FutureOptionProduct.get(session, "LO")


async def test_get_future_option_products(session: Session):
    await FutureOptionProduct.get(session)


async def test_get_future_products(session: Session):
    await FutureProduct.get(session)


async def test_get_nested_option_chain(session: Session):
    await NestedOptionChain.get(session, "SPY")


async def test_get_nested_future_option_chain(session: Session):
    await NestedFutureOptionChain.get(session, "ES")


async def test_get_warrants(session: Session):
    await Warrant.get(session)


async def test_get_warrant(session: Session):
    await Warrant.get(session, "NKLAW")


async def test_get_quantity_decimal_precisions(session: Session):
    await get_quantity_decimal_precisions(session)


async def test_get_option_chain(session: Session):
    chain = await get_option_chain(session, "SPY")
    assert chain != {}
    for options in chain.values():
        await Option.get(session, options[0].symbol)
        break


async def test_get_future_option_chain(session: Session):
    chain = await get_future_option_chain(session, "ES")
    assert chain != {}
    for options in chain.values():
        await FutureOption.get(session, options[0].symbol)
        break


def test_streamer_symbol_to_occ():
    dxf = ".SPY240324P480.5"
    occ = "SPY   240324P00480500"
    assert Option.streamer_symbol_to_occ(dxf) == occ


def test_occ_to_streamer_symbol():
    dxf = ".SPY240324P480.5"
    occ = "SPY   240324P00480500"
    assert Option.occ_to_streamer_symbol(occ) == dxf


@pytest.mark.parametrize(
    "dxf, occ",
    [
        (".SPY240324P480", "SPY   240324P00480000"),
        (".SPY240324P480.5", "SPY   240324P00480500"),
        (".SPY240324P480.55", "SPY   240324P00480550"),
        (".SPY240324P480.125", "SPY   240324P00480125"),
        (".A240324C0", "A     240324C00000000"),
        (".A240324C0.001", "A     240324C00000001"),
        (".SPY1240324P480.55", "SPY1  240324P00480550"),
        (".ABC123240324C12.345", "ABC123240324C00012345"),
        (".SPXW240324C5000", "SPXW  240324C05000000"),
        (".SPY240324P99999.999", "SPY   240324P99999999"),
        (".1240324C1", "1     240324C00001000"),
    ],
)
def test_option_symbol_round_trip(dxf: str, occ: str):
    assert Option.streamer_symbol_to_occ(dxf) == occ
    assert Option.occ_to_streamer_symbol(occ) == dxf


def test_option_symbol_normalizes_strike_padding():
    occ = "SPY   240324P00480550"
    assert Option.streamer_symbol_to_occ(".SPY240324P00480.550") == occ
    assert Option.occ_to_streamer_symbol(occ) == ".SPY240324P480.55"


def test_option_symbol_conversion_ignores_decimal_context():
    with localcontext() as context:
        context.prec = 4
        occ = "SPY   240324P99999999"
        dxf = ".SPY240324P99999.999"
        assert Option.occ_to_streamer_symbol(occ) == dxf
        assert Option.streamer_symbol_to_occ(dxf) == occ


@pytest.mark.parametrize(
    "symbol",
    [
        "",
        "SPY240324P480.5",
        ".spy240324P480.5",
        ".ABCDEFG240324P480.5",
        ".SPY240324X480.5",
        ".SPY240324P100000",
        ".SPY240324P480.1234",
        ".SPY240324P480.5junk",
        ".SPY240324P480.5\n",
        ".SPY240324P.5",
        ".SPY240324P480.",
        ".SPY240324P-480.5",
        ".SPY240324P+480.5",
        ".SPY240324P4.8e2",
        ".SPY24324P480.5",
        ".SPY240324P٤٨٠.5",
        ".SPY٢٤٠٣٢٤P480.5",
    ],
)
def test_streamer_symbol_to_occ_rejects_invalid_input(symbol: str):
    assert Option.streamer_symbol_to_occ(symbol) == ""


@pytest.mark.parametrize(
    "symbol",
    [
        "",
        " " * 21,
        "SPY  240324P00480500",
        "SPY    240324P00480500",
        "SPY   240324P00480500junk",
        "SPY   240324P00480500\n",
        "SP Y  240324P00480500",
        "spy   240324P00480500",
        "SPY   240324X00480500",
        "SPY   240324P00480x00",
        "SPY   240324P0048050",
        "SPY   240324P004805000",
        "SPY   240324P-0480500",
        "SPY   ٢٤٠٣٢٤P00480500",
        "SPY   240324P٠٠٤٨٠٥٠٠",
    ],
)
def test_occ_to_streamer_symbol_rejects_invalid_input(symbol: str):
    assert Option.occ_to_streamer_symbol(symbol) == ""


@pytest.fixture
def option_fields() -> dict[str, Any]:
    return {
        "instrument_type": InstrumentType.EQUITY_OPTION,
        "symbol": "SPY   240324P00480550",
        "active": True,
        "strike_price": Decimal("480.55"),
        "root_symbol": "SPY",
        "underlying_symbol": "SPY",
        "expiration_date": date(2024, 3, 24),
        "exercise_style": "American",
        "shares_per_contract": 100,
        "option_type": OptionType.PUT,
        "option_chain_type": "Standard",
        "expiration_type": "Regular",
        "settlement_type": "PM",
        "stops_trading_at": datetime(2024, 3, 24, 20, tzinfo=UTC),
        "market_time_instrument_collection": "Equity Option",
        "days_to_expiration": 1,
        "is_closing_only": False,
    }


@pytest.mark.parametrize(
    "symbol, root, strike, expected",
    [
        ("SPY   240324P00480000", "SPY", "480", ".SPY240324P480"),
        ("SPY   240324P00480550", "SPY", "480.55", ".SPY240324P480.55"),
        ("SPY   240324P00480125", "SPY", "480.125", ".SPY240324P480.125"),
        ("SPY1  240324P00480550", "SPY1", "480.55", ".SPY1240324P480.55"),
        ("SPXW  240324P05000000", "SPXW", "5000", ".SPXW240324P5000"),
    ],
)
@pytest.mark.parametrize("explicit_empty", [False, True])
def test_option_streamer_symbol_fallback(
    option_fields: dict[str, Any],
    symbol: str,
    root: str,
    strike: str,
    expected: str,
    explicit_empty: bool,
):
    option_fields.update(
        symbol=symbol,
        root_symbol=root,
        underlying_symbol="SPX" if root == "SPXW" else "SPY",
        strike_price=Decimal(strike),
    )
    if explicit_empty:
        option_fields["streamer_symbol"] = ""
    assert Option(**option_fields).streamer_symbol == expected


def test_option_preserves_api_streamer_symbol(option_fields: dict[str, Any]):
    supplied = ".SPY240324P480.550"
    option = Option(**option_fields, streamer_symbol=supplied)
    assert option.streamer_symbol == supplied
