import asyncio


class Notifier:
    def __init__(self, tools: list):
        self.tools = tools or []

        self.slack_tool = next(
            (t for t in self.tools if t.name == "conversations_add_message"),
            None,
        )

    async def send_slack(self, channel: str, text: str):
        if not self.slack_tool:
            print("⚠️ Slack tool not available, skipping alert")
            return

        try:
            await self.slack_tool.ainvoke(
                {
                    "channel_id": channel,
                    "payload": text,
                    "content_type": "text/markdown",
                }
            )
        except Exception as e:
            print(f"Failed to send slack alert: {e}")

    def send_slack_async(self, channel: str, text: str):
        """
        Safe fire-and-forget wrapper for FastAPI/LangGraph
        """
        try:
            loop = asyncio.get_running_loop()
            task = loop.create_task(self.send_slack(channel, text))
            task.add_done_callback(
                lambda t: (
                    print(f"Slack notifier error: {t.exception()}")
                    if t.exception()
                    else None
                )
            )

        except RuntimeError:
            asyncio.run(self.send_slack(channel, text))
