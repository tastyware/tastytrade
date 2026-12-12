import json
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from tastytrade.order import (
    InstrumentType,
    Leg,
    LimitOrder,
    OrderAction,
    OrderCondition,
    OrderConditionPriceComponent,
    OrderRule,
    OTOOrder,
    PlacedOrder,
    UnplacedOrder,
)

WHEN = datetime(2026, 12, 14, 15, tzinfo=UTC)


@pytest.fixture
def condition() -> OrderCondition:
    return OrderCondition(
        action="route",
        symbol="SPY",
        instrument_type=InstrumentType.EQUITY,
        indicator="last",
        comparator="gte",
        threshold=Decimal("600"),
    )


@pytest.fixture
def order() -> LimitOrder:
    return LimitOrder(
        legs=[
            Leg(
                instrument_type=InstrumentType.EQUITY,
                symbol="SPY",
                action=OrderAction.BUY_TO_OPEN,
                quantity=1,
            )
        ],
        price=Decimal("-1"),
    )


@pytest.mark.parametrize("field", ["route-after", "cancel-at"])
def test_order_rule_only_needs_requested_schedule(field: str):
    rule = OrderRule.model_validate({field: WHEN})
    assert rule.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        field: "2026-12-14T15:00:00Z"
    }


def test_order_condition_does_not_require_execution_state(condition: OrderCondition):
    assert condition.id is None
    assert condition.triggered_at is None
    assert condition.triggered_value is None
    assert condition.is_threshold_based_on_notional is None
    assert condition.price_components is None


@pytest.mark.parametrize("missing", ["action", "indicator", "comparator", "threshold"])
def test_order_condition_still_requires_condition_inputs(missing: str):
    fields: dict[str, Any] = {
        "action": "route",
        "indicator": "last",
        "comparator": "gte",
        "threshold": "600",
    }
    del fields[missing]
    with pytest.raises(ValidationError):
        OrderCondition.model_validate(fields)


def test_order_condition_can_use_price_components():
    component = OrderConditionPriceComponent(
        symbol="SPY",
        instrument_type=InstrumentType.EQUITY,
        quantity=Decimal(1),
        quantity_direction="Long",
    )
    condition = OrderCondition(
        action="route",
        indicator="nat",
        comparator="gte",
        threshold=Decimal("600"),
        price_components=[component],
    )
    assert condition.symbol is None
    assert condition.instrument_type is None
    assert condition.price_components == [component]


@pytest.mark.parametrize("key", ["order-conditions", "conditions", "order_conditions"])
def test_order_rule_accepts_condition_aliases(key: str, condition: OrderCondition):
    rule = OrderRule.model_validate(
        {key: [condition.model_dump(by_alias=True, exclude_none=True)]}
    )
    assert rule.order_conditions == [condition]


@pytest.mark.parametrize("dump_json", [False, True])
def test_order_request_uses_conditions_key(
    order: LimitOrder, condition: OrderCondition, dump_json: bool
):
    rule = OrderRule(order_conditions=[condition])
    order.rules = rule
    if dump_json:
        payload = json.loads(order.model_dump_json(by_alias=True, exclude_none=True))
    else:
        payload = order.model_dump(mode="json", by_alias=True, exclude_none=True)
    assert payload["rules"] == {
        "conditions": [
            {
                "action": "route",
                "symbol": "SPY",
                "instrument-type": "Equity",
                "indicator": "last",
                "comparator": "gte",
                "threshold": "600",
            }
        ]
    }
    assert payload["price"] == "1"
    assert payload["price-effect"] == "Debit"
    # Request serialization must not alter the shared rule's response representation.
    assert "order-conditions" in rule.model_dump(by_alias=True, exclude_none=True)
    assert rule.order_conditions == [condition]


def test_order_request_serializes_schedule_only(order: LimitOrder):
    order.rules = OrderRule(route_after=WHEN)
    payload = json.loads(order.model_dump_json(by_alias=True, exclude_none=True))
    assert payload["rules"] == {"route-after": "2026-12-14T15:00:00Z"}


@pytest.mark.parametrize("empty", [None, []])
def test_order_request_with_empty_conditions(
    order: LimitOrder, empty: list[OrderCondition] | None
):
    order.rules = OrderRule(order_conditions=empty)
    payload = json.loads(order.model_dump_json(by_alias=True, exclude_none=True))
    assert payload["rules"] == ({} if empty is None else {"conditions": []})


def test_order_request_without_rules(order: LimitOrder):
    payload = json.loads(order.model_dump_json(by_alias=True, exclude_none=True))
    assert "rules" not in payload


def test_order_request_can_exclude_rules(order: LimitOrder, condition: OrderCondition):
    order.rules = OrderRule(order_conditions=[condition])
    payload = json.loads(
        order.model_dump_json(by_alias=True, exclude_none=True, exclude={"rules"})
    )
    assert "rules" not in payload


def test_complex_order_serializes_nested_rules(
    order: LimitOrder, condition: OrderCondition
):
    order.rules = OrderRule(order_conditions=[condition])
    complex_order = OTOOrder(trigger_order=order, orders=[order])
    payload = json.loads(
        complex_order.model_dump_json(by_alias=True, exclude_none=True)
    )
    assert "conditions" in payload["trigger-order"]["rules"]
    assert "conditions" in payload["orders"][0]["rules"]
    assert "order-conditions" not in payload["trigger-order"]["rules"]
    assert "order-conditions" not in payload["orders"][0]["rules"]


@pytest.mark.parametrize("rule_key", ["order-rule", "rules", "order_rule"])
@pytest.mark.parametrize("key", ["order-conditions", "conditions"])
def test_placed_order_preserves_rule_execution_state(
    rule_key: str, key: str, order: LimitOrder
):
    data: dict[str, Any] = {
        "id": 1,
        "account-number": "TEST",
        "time-in-force": "Day",
        "order-type": "Limit",
        "underlying-symbol": "SPY",
        "underlying-instrument-type": "Equity",
        "status": "Live",
        "cancellable": True,
        "editable": True,
        "edited": False,
        "updated-at": WHEN.isoformat(),
        "legs": [leg.model_dump(by_alias=True) for leg in order.legs],
        rule_key: {
            "route-after": WHEN.isoformat(),
            "routed-at": WHEN.isoformat(),
            "cancel-at": None,
            "cancelled-at": None,
            key: [
                {
                    "id": "condition-1",
                    "action": "route",
                    "symbol": "SPY",
                    "instrument-type": "Equity",
                    "indicator": "last",
                    "comparator": "gte",
                    "threshold": "600",
                    "is-threshold-based-on-notional": False,
                    "triggered-at": WHEN.isoformat(),
                    "triggered-value": "601",
                    "price-components": [],
                }
            ],
        },
    }
    placed = PlacedOrder.model_validate(data)
    rule = placed.order_rule
    assert rule is not None
    assert rule.routed_at == WHEN
    assert rule.cancelled_at is None
    assert rule.order_conditions is not None
    condition = rule.order_conditions[0]
    assert condition.id == "condition-1"
    assert condition.triggered_at == WHEN
    assert condition.triggered_value == Decimal("601")
    assert condition.is_threshold_based_on_notional is False
    payload = placed.model_dump(mode="json", by_alias=True, exclude_none=True)
    assert "order-conditions" in payload["order-rule"]
    assert "conditions" not in payload["order-rule"]


def test_dry_run_order_parses_pending_rules(
    order: LimitOrder, condition: OrderCondition
):
    # The live dry-run endpoint returns rules.conditions without execution metadata.
    data = {
        "account-number": "TEST",
        "time-in-force": "Day",
        "order-type": "Limit",
        "underlying-symbol": "SPY",
        "underlying-instrument-type": "Equity",
        "status": "Received",
        "cancellable": True,
        "editable": True,
        "edited": False,
        "updated-at": WHEN.isoformat(),
        "legs": [leg.model_dump(by_alias=True) for leg in order.legs],
        "rules": {
            "conditions": [condition.model_dump(by_alias=True, exclude_none=True)]
        },
    }
    unplaced = UnplacedOrder.model_validate(data)
    assert unplaced.order_rule is not None
    assert unplaced.order_rule.order_conditions == [condition]
    assert unplaced.order_rule.routed_at is None
    assert unplaced.order_rule.cancelled_at is None
