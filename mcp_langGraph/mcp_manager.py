
from mcp.client.streamable_http import streamable_http_client
from mcp import ClientSession


class MCPManager:
    def __init__(self, url: str):
        self.url = url
        self.transport_ctx = None
        self.session_ctx = None
        self.session: ClientSession | None = None
        self.tools = []
        self.tool_map = {}

    async def connect(self):
        self.transport_ctx = streamable_http_client(self.url)
        read, write, _ = await self.transport_ctx.__aenter__()

        self.session_ctx = ClientSession(read, write)
        self.session = await self.session_ctx.__aenter__()

        await self.session.initialize()

        tools_response = await self.session.list_tools()

        self.tools = tools_response.tools
        self.tool_map = {tool.name: tool for tool in self.tools}

    async def call_tool(self, tool_name: str, arguments: dict):
        if self.session is None:
            raise RuntimeError("MCP session not initialized")

        return await self.session.call_tool(tool_name, arguments)
    
    async def close(self):
        if self.session_ctx:
            await self.session_ctx.__aexit__(None, None, None)

        if self.transport_ctx:
            await self.transport_ctx.__aexit__(None, None, None)

