from mcp.server.fastmcp import FastMCP

mcp = FastMCP("WeatherTools")


@mcp.tool()
def weather(city: str) -> str:
    return f"The weather in {city} is sunny and 30°C"


if __name__ == "__main__":
    mcp.run(transport="sse")