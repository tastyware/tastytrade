import os
from datetime import datetime
from decimal import Decimal

import pytest
from anyio import sleep

from tastytrade import Account, Session
from tastytrade.instruments import Equity
from tastytrade.order import (
    FillInfo,
    LimitOrder,
    NewOrder,
    NotionalOrder,
    OCOOrder,
    OrderAction,
    OrderTimeInForce,
    OTOCOOrder,
    PlacedLimitOrder,
    PlacedOrder,
    StopOrder,
)
from tastytrade.utils import TastytradeError, now_in_new_york

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def session(anyio_backend: str) -> Session:
    return Session(os.environ["TT_SECRET"], os.environ["TT_REFRESH"])


@pytest.fixture(scope="module")
def account_number() -> str:
    return os.environ["TT_ACCOUNT"]


@pytest.fixture(scope="module")
async def account(anyio_backend: str, session: Session, account_number: str):
    yield await Account.get(session, account_number)


async def test_get_account(account: Account):
    pass


async def test_get_accounts(session: Session):
    assert await Account.get(session)


async def test_get_trading_status(session: Session, account: Account):
    await account.get_trading_status(session)


async def test_get_balances(session: Session, account: Account):
    await account.get_balances(session)


async def test_get_balance_snapshots(session: Session, account: Account):
    await account.get_balance_snapshots(session)


async def test_get_positions(session: Session, account: Account):
    await account.get_positions(session)


async def test_get_history(session: Session, account: Account):
    hist = await account.get_history(session, page_offset=0)
    tid = hist[0].id
    await account.get_transaction(session, tid)


async def test_get_total_fees(session: Session, account: Account):
    await account.get_total_fees(session)


async def test_get_margin_requirements(session: Session, account: Account):
    await account.get_margin_requirements(session)


@pytest.mark.parametrize(
    "time_back, start_time",
    [
        ("1y", None),
        (None, datetime(2024, 1, 1)),
        pytest.param(None, None, marks=pytest.mark.xfail, id="intentional_fail"),
    ],
)
async def test_get_net_liquidating_value_history(
    session: Session,
    account: Account,
    time_back: str | None,
    start_time: datetime | None,
):
    await sleep(1)
    await account.get_net_liquidating_value_history(
        session, time_back=time_back, start_time=start_time
    )


async def test_get_order_history(session: Session, account: Account):
    await account.get_order_history(session, page_offset=0)


async def test_get_complex_order_history(session: Session, account: Account):
    await account.get_complex_order_history(session, page_offset=0)


async def test_get_live_orders(session: Session, account: Account):
    await account.get_live_orders(session)


@pytest.fixture(scope="module")
async def new_order(session: Session) -> LimitOrder:
    symbol = await Equity.get(session, "F")
    leg = symbol.build_leg(1, OrderAction.BUY_TO_OPEN)
    return LimitOrder(
        time_in_force=OrderTimeInForce.GTC,
        legs=[leg],
        price=Decimal(-2),
    )


@pytest.fixture(scope="module")
async def notional_order(session: Session) -> NotionalOrder:
    symbol = await Equity.get(session, "AAPL")
    leg = symbol.build_leg(None, OrderAction.BUY_TO_OPEN)
    return NotionalOrder(
        time_in_force=OrderTimeInForce.GTC,
        legs=[leg],
        value=Decimal(-5),
    )


@pytest.fixture(scope="module")
async def placed_order(
    session: Session, account: Account, new_order: LimitOrder
) -> PlacedLimitOrder:
    return (await account.place_order(session, new_order, dry_run=False)).order


async def test_place_order(placed_order: PlacedLimitOrder):
    assert placed_order.legs[0].multiplier == 1
    with pytest.raises(TastytradeError):
        _ = placed_order.average_fill_price()
    fill_price = Decimal(2)
    placed_order.legs[0].fills = [
        FillInfo(
            fill_id="fill",
            quantity=Decimal(1),
            fill_price=fill_price,
            filled_at=now_in_new_york(),
        )
    ]
    assert placed_order.average_fill_price() == Decimal(2)


async def test_place_notional_order(
    session: Session, account: Account, notional_order: NotionalOrder
):
    await account.place_order(session, notional_order, dry_run=True)


async def test_get_order(session: Session, account: Account, placed_order: PlacedOrder):
    await sleep(3)
    placed = await account.get_order(session, placed_order.id)
    assert placed.id == placed_order.id


async def test_replace_and_delete_order(
    session: Session,
    account: Account,
    new_order: LimitOrder,
    placed_order: PlacedOrder,
):
    modified_order = new_order.model_copy(deep=True)
    modified_order.price = Decimal("-2.01")
    replaced = await account.replace_order(session, placed_order.id, modified_order)
    await sleep(3)
    await account.delete_order(session, replaced.id)


async def test_place_otoco_order(session: Session, account: Account):
    await sleep(3)
    symbol = await Equity.get(session, "AAPL")
    opening = symbol.build_leg(1, OrderAction.BUY_TO_OPEN)
    closing = symbol.build_leg(1, OrderAction.SELL_TO_CLOSE)
    otoco = OTOCOOrder(
        trigger_order=LimitOrder(
            time_in_force=OrderTimeInForce.GTC,
            legs=[opening],
            price=Decimal("-2"),  # won't fill
        ),
        take_profit=LimitOrder(
            time_in_force=OrderTimeInForce.GTC,
            legs=[closing],
            price=Decimal("400"),  # won't fill
        ),
        stop_loss=StopOrder(
            time_in_force=OrderTimeInForce.GTC,
            legs=[closing],
            stop_trigger=Decimal("1.5"),  # won't fill
        ),
    )
    resp = await account.place_complex_order(session, otoco, dry_run=True)
    assert not resp.errors
    resp = await account.place_complex_order(session, otoco, dry_run=False)
    await sleep(3)
    await account.delete_complex_order(session, resp.complex_order.id)


async def test_get_live_complex_orders(session: Session, account: Account):
    orders = await account.get_live_complex_orders(session)
    assert orders != []


@pytest.mark.xfail
async def test_place_oco_order(session: Session, account: Account):
    # account must have a share of F for this to work
    symbol = await Equity.get(session, "F")
    closing = symbol.build_leg(1, OrderAction.SELL_TO_CLOSE)
    oco = OCOOrder(
        take_profit=LimitOrder(
            time_in_force=OrderTimeInForce.GTC,
            legs=[closing],
            price=Decimal(1000),  # will never fill
        ),
        stop_loss=StopOrder(
            time_in_force=OrderTimeInForce.GTC,
            legs=[closing],
            stop_trigger=Decimal("0.02"),  # will never fill
        ),
    )
    resp2 = await account.place_complex_order(session, oco, dry_run=False)
    await sleep(3)
    # test get complex order
    _ = await account.get_complex_order(session, resp2.complex_order.id)
    await account.delete_complex_order(session, resp2.complex_order.id)


async def test_follow_order(session: Session, account: Account, new_order: NewOrder):
    copy = new_order.model_copy(deep=True)

    async def adjust():
        for _ in range(4):
            yield
            await sleep(3)
            copy.price -= Decimal("0.01")  # type: ignore

    with pytest.raises(TastytradeError, match="fill order in time"):
        async for placed in account.follow_order(session, copy, adjustments=adjust()):
            assert placed.price == copy.price
