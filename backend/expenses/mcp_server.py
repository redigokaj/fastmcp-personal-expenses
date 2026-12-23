"""The MCP server: read-only tools over the expenses database, protected by JWT."""

from datetime import date
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import JWTVerifier
from fastmcp.server.dependencies import get_access_token
from pydantic import Field

from . import db
from .auth import ALGORITHM, SCOPE_READ
from .config import Settings

Category = Annotated[
    str | None, Field(description="Exact category name, as returned by describe_expenses")
]
Search = Annotated[
    str | None,
    Field(description="Text to find in the merchant or description, e.g. 'laptop'. One term only."),
]
StartDate = Annotated[date | None, Field(description="Earliest date to include, YYYY-MM-DD")]
EndDate = Annotated[date | None, Field(description="Latest date to include, YYYY-MM-DD")]
MinAmount = Annotated[float | None, Field(ge=0, description="Smallest amount in EUR to include")]
MaxAmount = Annotated[float | None, Field(ge=0, description="Largest amount in EUR to include")]

READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}


def create_mcp(settings: Settings) -> FastMCP:
    mcp = FastMCP(
        name="Expense Tracker",
        instructions=(
            "Personal expenses of the authenticated user, in EUR. Call describe_expenses first to "
            "learn the categories and date range. Use summarize_expenses for totals and "
            "query_expenses for individual purchases."
        ),
        auth=JWTVerifier(
            public_key=settings.jwt_secret,
            algorithm=ALGORITHM,
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            required_scopes=[SCOPE_READ],
        ),
    )
    path = settings.database_path

    @mcp.tool(annotations=READ_ONLY)
    def describe_expenses() -> dict:
        """List the user's expense categories, the date range covered and the number of expenses."""
        return db.describe(path, _current_user_id())

    @mcp.tool(annotations=READ_ONLY)
    def query_expenses(
        category: Category = None,
        search: Search = None,
        start_date: StartDate = None,
        end_date: EndDate = None,
        min_amount: MinAmount = None,
        max_amount: MaxAmount = None,
        sort_by: db.SortBy = "date_desc",
        limit: Annotated[int, Field(ge=1, le=200)] = 50,
    ) -> dict:
        """Find individual expenses. All filters are optional and combine with AND.

        matching_count and matching_total cover every match, even when limit truncates the list.
        """
        return db.find_expenses(
            path,
            _current_user_id(),
            sort_by=sort_by,
            limit=limit,
            category=category,
            search=search,
            start_date=start_date,
            end_date=end_date,
            min_amount=min_amount,
            max_amount=max_amount,
        )

    @mcp.tool(annotations=READ_ONLY)
    def summarize_expenses(
        group_by: db.GroupBy,
        category: Category = None,
        search: Search = None,
        start_date: StartDate = None,
        end_date: EndDate = None,
        min_amount: MinAmount = None,
        max_amount: MaxAmount = None,
    ) -> dict:
        """Total spending grouped by category, month, merchant or payment method, with filters.

        Each group also has the average, smallest and largest single expense, which shows how much
        a recurring bill varies.
        """
        return db.summarize(
            path,
            _current_user_id(),
            group_by,
            category=category,
            search=search,
            start_date=start_date,
            end_date=end_date,
            min_amount=min_amount,
            max_amount=max_amount,
        )

    return mcp


def create_mcp_http_app(settings: Settings):
    # Stateless: clients keep working across server restarts.
    # The Host/Origin guard defends servers that trust any local caller. Here every request needs
    # a bearer token, and the guard would reject the tunnel's *.gradio.live hostname.
    return create_mcp(settings).http_app(
        path="/mcp", stateless_http=True, host_origin_protection=False
    )


def _current_user_id() -> int:
    token = get_access_token()
    if token is None:
        raise PermissionError("Authentication required")
    return int(token.claims["sub"])
