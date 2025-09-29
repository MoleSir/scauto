from app.rag.database import KnowledgeBase
from app.config import LLMConfig
from openai import OpenAI


class ChatLLM:
    def __init__(self, config: LLMConfig):
        self.config = config
        self.client = OpenAI(
            api_key=self.config.api_key,
            base_url=self.config.base_url,
        )
    
    def chat(self, prompt: str) -> str:
        response = self.client.chat.completions.create(
            messages=[
                {'role': 'user', 'content': prompt},
            ],
            model=self.config.chat_model,
        )

        return response.choices[0].message.content


class ChatMemoryLLM:
    def __init__(self, config: LLMConfig, system_prompt: str = "You are a helpful assistant."):
        self.config = config
        self.client = OpenAI(
            api_key=self.config.api_key,
            base_url=self.config.base_url,
        )

        self.system_prompt = system_prompt
        self.history = [{'role': 'system', 'content': self.system_prompt}]

    def chat(self, prompt: str, temperature: float=0.2) -> str:
        self.history.append({'role': 'user', 'content': prompt})
        response = self.client.chat.completions.create(
            messages=self.history,
            model=self.config.chat_model,
            temperature=temperature,
        )
        content = response.choices[0].message.content
        self.history.append({'role': 'assistant', 'content': content})
        return content
    
    def reset(self):
        self.history = [{'role': 'system', 'content': self.system_prompt}]

    
class ChatLLMWithRAG:
    def __init__(self, config: LLMConfig):
        self.llm = ChatLLM(config)
        self.db = KnowledgeBase()

    def chat(self, prompt: str, top_k: int = 5, alpha: float = 0.7) -> str:
        # 增加 RAG
        results = self.db.search(prompt, top_k, alpha)
        context = "\n\n".join(map(lambda r: r.text, results))
        prompt = f"Answer user questions based on the following\n\n{context}\n\nUser questions:{prompt}"

        return self.llm.chat(prompt)
