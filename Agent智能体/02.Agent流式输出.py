from langchain.agents import create_agent
from langchain_community.chat_models import ChatTongyi
from langchain_core.tools import tool


@tool(description="获取股价，传入股票名称，返回字符串信息")
def get_price(name):
    return f"{name}的股票价格是100"

@tool(description="获取股票信息，传入股票名称，返回字符串信息")
def get_info(name):
    return f"{name}是一家上市公司，专注于黄金研究"

agent = create_agent(
    model= ChatTongyi(model="qwen3-max"),
    tools=[get_price,get_info],
    system_prompt="你是一个助手，可以回答股票相关用户问题，记住告知我思考过程，让我知道你为什么调用某个工具"
)

for chunk in agent.stream(
        {"messages": [{"role":"user","content": "软开股价多少，介绍一下"}]},
    stream_mode="values"
):
    lastest_message = chunk['messages'][-1]
    if lastest_message.content:
        print(type(lastest_message).__name__, lastest_message.content)

    try:
        if lastest_message.tool_calls:
            print(f"工具调用：{[tc['name'] for tc in lastest_message.tool_calls]}")
    # 如果没有调用工具，则不会返回该字段，所以会报错并忽略
    except AttributeError:
        pass