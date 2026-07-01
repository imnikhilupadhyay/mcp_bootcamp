


from mcp.server.fastmcp import FastMCP
# import inspect

mcp = FastMCP("Real Estate Pricing Server")

# print(inspect.signature(FastMCP.run))


PROPERTY = {
    "address": "742 Evergreen Terrace",
    "listed_price": 485000,
    "sqft": 2400,
    "buyer_budget": 460000,
    "seller_floor": 445000,
}


RECENT_SALES = [
    {
        "address": "740 Evergreen Terrace",
        "price": 455000,
        "sqft": 2350,
    },
    {
        "address": "750 Evergreen Terrace",
        "price": 468000,
        "sqft": 2450,
    },
    {
        "address": "733 Evergreen Terrace",
        "price": 461000,
        "sqft": 2380,
    },
]


@mcp.tool()
def get_market_price(address: str) -> dict:
    """
    Estimate market value using comparable sales.
    """

    if address != PROPERTY["address"]:
        return {
            "found": False,
            "message": "Property not found",
        }

    avg_price_sqft = sum(
        sale["price"] / sale["sqft"]
        for sale in RECENT_SALES
    ) / len(RECENT_SALES)

    estimated_price = round(
        avg_price_sqft * PROPERTY["sqft"]
    )

    return {
        "found": True,
        "address": address,
        "estimated_price": estimated_price,
        "price_per_sqft": round(avg_price_sqft, 2),
        "confidence": "medium",
    }


@mcp.tool()
def get_recent_sales(address: str) -> dict:
    """
    Return comparable sales.
    """

    if address != PROPERTY["address"]:
        return {
            "found": False,
            "message": "Property not found",
        }

    return {
        "found": True,
        "sales": RECENT_SALES,
    }


@mcp.tool()
def validate_offer(
    role: str,
    offer_price: int,
) -> dict:
    """
    Validate buyer/seller offer.
    """

    role = role.lower()

    if role == "buyer":
        return {
            "valid": offer_price <= PROPERTY["buyer_budget"],
            "reason": f"Buyer budget is ${PROPERTY['buyer_budget']:,}",
        }

    if role == "seller":
        return {
            "valid": offer_price >= PROPERTY["seller_floor"],
            "reason": f"Seller floor is ${PROPERTY['seller_floor']:,}",
        }

    return {
        "valid": False,
        "reason": "Role must be buyer or seller",
    }


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http"
    )
