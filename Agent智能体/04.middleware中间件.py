from langchain.agents import AgentState, create_agent
from langchain.agents.middleware import before_agent, after_agent, before_model, after_model, wrap_model_call,wrap_tool_call
from langchain_community.chat_models import ChatTongyi
from langchain_core.tools import tool
from langgraph.runtime import Runtime


# middleware中间件

@tool(description="查询天气")
def get_weather() -> str:
    return "晴天"


@before_agent
def log_before_agent(state: AgentState, runtime: Runtime) -> None:
    print(f"[before_agent]agent启动，并附带 {len(state['messages'])} 消息")


@after_agent
def log_completion(state: AgentState, runtime: Runtime) -> None:
    print(f"[after_agent]Agent 结束，并附带 {len(state['messages'])} 消息")


@before_model
def log_before_model(state: AgentState, runtime: Runtime) -> None:
    print(f"[before_model]模型即将调用，并附带 {len(state['messages'])} 消息")


@after_model
def log_latest_message(state: AgentState, runtime: Runtime) -> None:
    print(f"[after_model]模型调用结束，并附带 {len(state['messages'])} 消息")


@wrap_model_call
def retry_on_error(request, handler):
    print("模型调用了")
    return handler(request)

@wrap_tool_call
def monitor_tool(request, handler):
    print(f"工具执行；{request.tool_call['name']}")
    print(f"工具执行传入参数：{request.tool_call['args']}")
    return handler(request)

agent = create_agent(
    model=ChatTongyi(model="qwen3-max"),
    tools=[get_weather],
    middleware=[monitor_tool, retry_on_error, log_latest_message, log_before_model, log_completion, log_before_agent]
)

res = agent.invoke({"messages": [{"role": "user", "content": "今天天气如何呀，如何穿衣"}]})
print("**********\n", res)
