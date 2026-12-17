"""Database-backed tools the voice agent can call during a conversation."""

import logging
import re
from datetime import datetime, timezone

from livekit.agents import RunContext, function_tool
from sqlalchemy import select

from shared.db.engine import AsyncSessionLocal
from shared.db.models import OrderStatus, Refund
from shared.db.queries import (
    create_refund,
    get_order_by_order_number_with_restaurant_and_items,
    update_order_status,
)

logger = logging.getLogger("support-tools")

# Statuses where a new refund or complaint should not be opened again
_CLOSED_STATUSES = {OrderStatus.REFUND_REQUESTED, OrderStatus.COMPLAINT_RAISED}


def _normalize_order_number(raw: str) -> str:
    # Speech-to-text often yields "q b 1 0 0 1" or "QB-1001"
    return re.sub(r"[^A-Za-z0-9]", "", raw).upper()


def _describe_eta(eta: datetime) -> str:
    minutes = int((eta - datetime.now(timezone.utc)).total_seconds() // 60)
    if minutes >= 0:
        return f"expected in about {minutes} minutes"
    return f"{-minutes} minutes past the estimated delivery time"


class OrderTools:
    """Mixin with function tools; mix into an Agent subclass."""

    @function_tool()
    async def lookup_order(self, context: RunContext, order_number: str) -> dict:
        """Look up a customer's order by its order number (for example QB1001).

        Call this before discussing any order details, status, items, or refunds.

        Args:
            order_number: The order number the customer gives, e.g. "QB1001".
        """
        number = _normalize_order_number(order_number)
        async with AsyncSessionLocal() as db:
            order = await get_order_by_order_number_with_restaurant_and_items(db, number)
        if order is None:
            return {"found": False, "message": f"No order found with number {number}."}

        return {
            "found": True,
            "order_number": order.order_number,
            "restaurant": order.restaurant.name,
            "restaurant_phone": order.restaurant.phone,
            "status": order.status.value,
            "total_amount": order.total_amount,
            "delivery_address": order.delivery_address,
            "delivery_timing": (
                _describe_eta(order.estimated_delivery_at)
                if order.status not in {OrderStatus.DELIVERED, OrderStatus.CANCELLED}
                else None
            ),
            "items": [
                {
                    "name": i.item_name,
                    "quantity": i.item_quantity,
                    "price": i.item_price,
                    "reported_missing": i.is_missing,
                }
                for i in order.items
            ],
        }

    @function_tool()
    async def request_refund(
        self, context: RunContext, order_number: str, reason: str, amount: float | None = None
    ) -> dict:
        """Submit a refund request for an order after confirming it with the customer.

        Args:
            order_number: The order number, e.g. "QB1002".
            reason: Short reason for the refund, e.g. "garlic bread and cola missing".
            amount: Refund amount in dollars. Omit for a full refund, or for missing
                items (the amount is then calculated from the missing items).
        """
        number = _normalize_order_number(order_number)
        async with AsyncSessionLocal() as db:
            order = await get_order_by_order_number_with_restaurant_and_items(db, number)
            if order is None:
                return {"success": False, "message": f"No order found with number {number}."}
            existing_refund = await db.scalar(
                select(Refund.id).where(Refund.order_id == order.id).limit(1)
            )
            if order.status in _CLOSED_STATUSES or existing_refund is not None:
                return {
                    "success": False,
                    "message": "A refund or complaint is already open for this order.",
                }

            if amount is None:
                missing = sum(i.item_price * i.item_quantity for i in order.items if i.is_missing)
                amount = missing if missing > 0 else order.total_amount
            amount = round(min(max(amount, 0.0), order.total_amount), 2)
            if amount <= 0:
                return {"success": False, "message": "Refund amount must be greater than zero."}

            await create_refund(db, order.id, reason[:500], amount)

        logger.info("refund requested order=%s amount=%.2f", number, amount)
        return {
            "success": True,
            "amount": amount,
            "message": "Refund submitted. It typically takes 3 to 5 business days.",
        }

    @function_tool()
    async def escalate_to_human(self, context: RunContext, order_number: str, summary: str) -> dict:
        """Raise a complaint and escalate the case to a human specialist.

        Use when the issue can't be resolved by you, e.g. an order more than
        30 minutes late with no update, or the customer asks for a person.

        Args:
            order_number: The order number, e.g. "QB1001".
            summary: One-sentence summary of the problem for the specialist.
        """
        number = _normalize_order_number(order_number)
        async with AsyncSessionLocal() as db:
            order = await get_order_by_order_number_with_restaurant_and_items(db, number)
            if order is None:
                return {"success": False, "message": f"No order found with number {number}."}
            if order.status not in _CLOSED_STATUSES:
                await update_order_status(db, order.id, OrderStatus.COMPLAINT_RAISED)

        logger.info("escalated order=%s summary=%s", number, summary)
        return {
            "success": True,
            "message": "Case escalated. A specialist will contact the customer shortly.",
        }
