from langchain.agents import create_agent
from langchain_community.chat_models import ChatTongyi
from langchain_core.output_parsers import StrOutputParser
from langchain_core.tools import tool


@tool(description="获取天气情况")
def get_weather_tool():
    return "晴天"

agent = create_agent(
    model=ChatTongyi(model="qwen3-max"),
    tools=[get_weather_tool],
    system_prompt="你是一个天气助手，可以回答用户问题"
)

res = agent.invoke({
    "messages": [
        {"role": "user", "content": "今天天气如何？"}
    ]
})

parser = StrOutputParser()

for msg in res["messages"]:
    print(f"{type(msg).__name__}:{parser.invoke(msg)}")
