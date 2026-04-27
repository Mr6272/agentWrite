# writing_agent.py
"""
主文件：特定领域写作 Agent
DeepSeek 版本

主文件只负责：
1. 加载知识库文件
2. 检索相关资料
3. Planner 规划
4. Writer 初稿
5. Critic 审稿
6. Rewriter 重写

KnowledgeBase 的创建、保存、加载、管理，都放在 knowledge_base.py 里。
"""

import os
from dataclasses import dataclass

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from knowlageBase import load_kb_from_console, KnowledgeBase


# =========================
# 基础数据结构
# =========================

@dataclass
class WritingInput:
    """一次写作任务的输入"""
    task: str
    domain: str = "叙事游戏剧本"
    style: str = "平实细腻"
    max_context_docs: int = 6


@dataclass
class WritingResult:
    """一次写作任务的输出"""
    context: str
    plan: str
    draft: str
    critique: str
    final_text: str


# =========================
# Retriever
# =========================

class RetrieverModule:
    """
    根据当前写作任务，从知识库中找相关资料。
    """

    def __init__(self, kb: KnowledgeBase):
        self.kb = kb

    def retrieve(self, writing_input: WritingInput) -> str:
        docs = self.kb.search(
            query=writing_input.task,
            max_docs=writing_input.max_context_docs,
            required_types=None
        )

        if not docs:
            return "没有可用资料。"

        blocks = []

        for i, doc in enumerate(docs, start=1):
            blocks.append(
                f"""【资料 {i}】
类型：{doc.type}
来源：{doc.source}
优先级：{doc.priority}
标签：{", ".join(doc.tags or [])}

{doc.text}
"""
            )

        return "\n\n".join(blocks)


# =========================
# Planner
# =========================

class PlannerModule:
    """
    规划文章结构或剧情结构。
    """

    def __init__(self, llm: ChatOpenAI):
        self.chain = (
            ChatPromptTemplate.from_messages([
                ("system", """
你是一个特定领域写作规划器。

你的任务不是写正文，而是制定写作计划。

你需要输出：
1. 写作目标
2. 核心信息
3. 结构安排
4. 关键情绪/论点/剧情推进
5. 需要避免的问题
"""),
                ("human", """
领域：{domain}
风格：{style}

写作任务：
{task}

可用资料：
{context}

请输出写作计划。
""")
            ])
            | llm
        )

    def plan(self, writing_input: WritingInput, context: str) -> str:
        result = self.chain.invoke({
            "domain": writing_input.domain,
            "style": writing_input.style,
            "task": writing_input.task,
            "context": context,
        })

        return result.content


# =========================
# Writer
# =========================

class WriterModule:
    """
    根据计划和资料写初稿。
    """

    def __init__(self, llm: ChatOpenAI):
        self.chain = (
            ChatPromptTemplate.from_messages([
                ("system", """
你是一个特定领域写作助手。

你必须遵守：
1. 不违背给定资料
2. 不擅自添加重大设定
3. 符合指定领域和风格
4. 按照写作计划生成初稿
"""),
                ("human", """
领域：{domain}
风格：{style}

写作任务：
{task}

可用资料：
{context}

写作计划：
{plan}

请生成初稿。
""")
            ])
            | llm
        )

    def write(self, writing_input: WritingInput, context: str, plan: str) -> str:
        result = self.chain.invoke({
            "domain": writing_input.domain,
            "style": writing_input.style,
            "task": writing_input.task,
            "context": context,
            "plan": plan,
        })

        return result.content


# =========================
# Critic
# =========================

class CriticModule:
    """
    检查初稿问题。
    """

    def __init__(self, llm: ChatOpenAI):
        self.chain = (
            ChatPromptTemplate.from_messages([
                ("system", """
你是一个严格的写作审稿人。

你要检查：
1. 是否违背资料
2. 是否偏离任务
3. 是否结构混乱
4. 是否风格不稳定
5. 是否有逻辑漏洞
6. 是否有空泛、重复、无效内容

你要直接指出问题，不要讨好作者。
"""),
                ("human", """
领域：{domain}
风格：{style}

写作任务：
{task}

可用资料：
{context}

写作计划：
{plan}

初稿：
{draft}

请给出审稿意见。
""")
            ])
            | llm
        )

    def critique(
        self,
        writing_input: WritingInput,
        context: str,
        plan: str,
        draft: str
    ) -> str:
        result = self.chain.invoke({
            "domain": writing_input.domain,
            "style": writing_input.style,
            "task": writing_input.task,
            "context": context,
            "plan": plan,
            "draft": draft,
        })

        return result.content


# =========================
# Rewriter
# =========================

class RewriterModule:
    """
    根据 Critic 的意见重写。
    """

    def __init__(self, llm: ChatOpenAI):
        self.chain = (
            ChatPromptTemplate.from_messages([
                ("system", """
你是一个专业重写器。

你需要根据审稿意见改写文本。

要求：
1. 保留初稿中有效的部分
2. 修正审稿意见指出的问题
3. 不引入与资料冲突的新内容
4. 保持指定风格
5. 输出最终正文，不要解释修改过程
"""),
                ("human", """
领域：{domain}
风格：{style}

写作任务：
{task}

可用资料：
{context}

写作计划：
{plan}

初稿：
{draft}

审稿意见：
{critique}

请输出最终版本。
""")
            ])
            | llm
        )

    def rewrite(
        self,
        writing_input: WritingInput,
        context: str,
        plan: str,
        draft: str,
        critique: str
    ) -> str:
        result = self.chain.invoke({
            "domain": writing_input.domain,
            "style": writing_input.style,
            "task": writing_input.task,
            "context": context,
            "plan": plan,
            "draft": draft,
            "critique": critique,
        })

        return result.content


# =========================
# 总控 Agent
# =========================

class WritingAgent:
    """
    最简写作 Agent。

    流程：
    retrieve -> plan -> write -> critique -> rewrite
    """

    def __init__(self, kb: KnowledgeBase, model: str = "deepseek-chat"):
        self.llm = ChatOpenAI(
            model=model,
            api_key=os.getenv("DEEPSEEK_API_KEY"),
            base_url="https://api.deepseek.com",
            temperature=0.7,
        )

        self.retriever = RetrieverModule(kb)
        self.planner = PlannerModule(self.llm)
        self.writer = WriterModule(self.llm)
        self.critic = CriticModule(self.llm)
        self.rewriter = RewriterModule(self.llm)

    def run(self, writing_input: WritingInput) -> WritingResult:
        context = self.retriever.retrieve(writing_input)
        plan = self.planner.plan(writing_input, context)
        draft = self.writer.write(writing_input, context, plan)
        critique = self.critic.critique(writing_input, context, plan, draft)
        final_text = self.rewriter.rewrite(
            writing_input,
            context,
            plan,
            draft,
            critique
        )

        return WritingResult(
            context=context,
            plan=plan,
            draft=draft,
            critique=critique,
            final_text=final_text,
        )


# =========================
# 主入口
# =========================

def main():
    """
    主入口。

    默认用控制台加载知识库文件。
    """

    if not os.getenv("DEEPSEEK_API_KEY"):
        print("缺少环境变量 DEEPSEEK_API_KEY。")
        print("PowerShell 临时设置示例：")
        print('$env:DEEPSEEK_API_KEY="你的DeepSeek API Key"')
        return

    # 方式一：运行时手动输入要加载的知识库文件
    kb = load_kb_from_console()

    # 方式二：固定加载指定文件
    # 如果你想固定加载，把上面那行注释掉，打开下面这段：
    #
    # kb = load_kb_from_files([
    #     "kb/characters.json",
    #     "kb/world.json",
    #     "kb/plot.json",
    #     "kb/style.json",
    # ])

    if not kb.documents:
        print("当前没有加载任何知识资料。")
        return

    use_file = input("\n是否从文件读入写作提示词？(y/N)：").strip().lower()

    if use_file == "y":
        file_path = input("请输入提示词文件路径：").strip()

        if not file_path:
            print("文件路径不能为空。")
            return

        if not os.path.isfile(file_path):
            print(f"文件不存在：{file_path}")
            return

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                task = f.read().strip()
        except Exception as e:
            print(f"读取文件失败：{e}")
            return

        if not task:
            print("文件内容为空。")
            return

        print(f"已从文件读入提示词（{len(task)} 字符）")
    else:
        task = input("请输入写作任务：").strip()

        if not task:
            print("写作任务不能为空。")
            return

    domain = input("领域，默认：商业化电子游戏提案：").strip() or "游戏提案"
    style = input("平实，符合商业氛围和良好的提案要求").strip() or "平实，符合商业氛围和良好的提案要求"

    agent = WritingAgent(
        kb=kb,
        model="deepseek-v4-pro"
    )

    writing_input = WritingInput(
        domain=domain,
        style=style,
        task=task,
        max_context_docs=50
    )

    result = agent.run(writing_input)

    print("\n========== 检索资料 ==========\n")
    print(result.context)

    print("\n========== 写作计划 ==========\n")
    print(result.plan)

    print("\n========== 初稿 ==========\n")
    print(result.draft)

    print("\n========== 审稿意见 ==========\n")
    print(result.critique)

    print("\n========== 最终文本 ==========\n")
    print(result.final_text)


if __name__ == "__main__":
    main()
