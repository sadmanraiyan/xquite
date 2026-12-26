from sqlalchemy import and_, exists
from sqlalchemy.orm import aliased

from app.models import Transaction, TransferMatch


def needs_answer():
    """Filter for transactions we have to ask about.

    When both halves of a possible transfer are waiting, only the outgoing one
    asks. Its answer covers the other half.
    """
    outflow = aliased(Transaction)
    asked_elsewhere = exists().where(
        TransferMatch.inflow_id == Transaction.id,
        TransferMatch.status.in_(["review", "rejected"]),
        outflow.id == TransferMatch.outflow_id,
        outflow.flow == "pending",
    )
    return and_(Transaction.flow == "pending", ~asked_elsewhere)
