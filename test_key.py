from dotenv import load_dotenv
load_dotenv()

from langchain_anthropic import ChatAnthropic

llm = ChatAnthropic(model="claude-haiku-5-5", max_tokens=100)
print(llm.invoke("안녕하세요").content)