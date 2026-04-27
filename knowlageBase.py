# knowledge_base.py
"""
KnowledgeBase 专用文件

负责：
1. 定义 KnowledgeItem
2. 管理知识库数据
3. 保存 JSON 文件
4. 加载 JSON 文件
5. 控制台创建 / 添加 / 查看知识库
6. 给主 Agent 提供可检索的资料
"""

import os
import json
from dataclasses import dataclass, asdict
from typing import List, Optional


@dataclass
class KnowledgeItem:
    """
    一条知识资料。

    type 建议值：
    - character  人物设定
    - world      世界观 / 道具 / 地点
    - plot       剧情节点
    - style      文风规则
    - term       术语
    - example    样例
    - rule       硬规则
    - general    通用资料
    """

    text: str
    source: str = "manual"
    type: str = "general"
    priority: int = 1
    tags: Optional[List[str]] = None


class KnowledgeBase:
    """
    结构化普通知识库。

    当前版本不用向量库。
    检索逻辑：
    1. 标签命中加分
    2. 正文关键词命中加分
    3. priority 加分
    """

    def __init__(self):
        self.documents: List[KnowledgeItem] = []

    def add_documents(
        self,
        texts: List[str],
        source_name: str = "manual",
        type: str = "general",
        priority: int = 1,
        tags: Optional[List[str]] = None
    ):
        for text in texts:
            self.documents.append(
                KnowledgeItem(
                    text=text,
                    source=source_name,
                    type=type,
                    priority=priority,
                    tags=tags or []
                )
            )

    def search(
        self,
        query: str,
        max_docs: int = 6,
        required_types: Optional[List[str]] = None
    ) -> List[KnowledgeItem]:
        scored = []

        for doc in self.documents:
            if required_types and doc.type not in required_types:
                continue

            score = doc.priority

            # 标签命中：强加分
            for tag in doc.tags or []:
                if tag and tag in query:
                    score += 5

            # 正文关键词命中：弱加分
            words = (
                query
                .replace("，", " ")
                .replace("。", " ")
                .replace(",", " ")
                .replace(".", " ")
                .split()
            )

            for word in words:
                if word and word in doc.text:
                    score += 2

            if score > 0:
                scored.append((score, doc))

        scored.sort(key=lambda x: x[0], reverse=True)

        return [doc for score, doc in scored[:max_docs]]

    def save_to_file(self, file_path: str):
        """
        保存知识库到 JSON 文件。
        """

        folder = os.path.dirname(file_path)

        if folder:
            os.makedirs(folder, exist_ok=True)

        data = [asdict(doc) for doc in self.documents]

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"知识库已保存：{file_path}")

    def load_from_file(self, file_path: str):
        """
        从 JSON 文件加载知识库。

        注意：
        会覆盖当前 KnowledgeBase 内已有 documents。
        """

        if not os.path.exists(file_path):
            print(f"文件不存在：{file_path}")
            return

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.documents = []

        for item in data:
            self.documents.append(
                KnowledgeItem(
                    text=item.get("text", ""),
                    source=item.get("source", "manual"),
                    type=item.get("type", "general"),
                    priority=item.get("priority", 1),
                    tags=item.get("tags", []) or []
                )
            )

        print(f"知识库已加载：{file_path}，资料数量：{len(self.documents)}")

    def extend(self, other_kb: "KnowledgeBase"):
        """
        合并另一个知识库。
        """

        self.documents.extend(other_kb.documents)

    def list_documents(self):
        """
        控制台打印所有资料。
        """

        if not self.documents:
            print("当前知识库为空。")
            return

        for i, doc in enumerate(self.documents, start=1):
            print("=" * 50)
            print(f"编号：{i}")
            print(f"类型：{doc.type}")
            print(f"来源：{doc.source}")
            print(f"优先级：{doc.priority}")
            print(f"标签：{', '.join(doc.tags or [])}")
            print(f"内容：{doc.text}")


# =========================
# 控制台工具函数
# =========================

def input_tags() -> List[str]:
    """
    输入标签。

    例：
    齐欣然,蓝玫瑰钥匙,旧实验区
    """

    raw = input("标签，用英文逗号分隔，可留空：").strip()

    if not raw:
        return []

    return [tag.strip() for tag in raw.split(",") if tag.strip()]


def create_empty_kb_file():
    """
    创建空知识库文件。
    """

    file_path = input("请输入要创建的知识库文件路径，例如 kb/story_kb.json：").strip()

    if not file_path:
        print("路径不能为空。")
        return

    kb = KnowledgeBase()
    kb.save_to_file(file_path)


def add_item_to_kb_file():
    """
    向某个知识库文件添加一条资料。

    如果文件不存在，会自动创建。
    """

    file_path = input("请输入知识库文件路径，例如 kb/characters.json：").strip()

    if not file_path:
        print("路径不能为空。")
        return

    kb = KnowledgeBase()

    if os.path.exists(file_path):
        kb.load_from_file(file_path)
    else:
        print("文件不存在，将自动创建新知识库。")

    print("\n请输入资料内容。")
    text = input("内容：").strip()

    if not text:
        print("内容不能为空。")
        return

    source = input("来源，例如 人物小传 / 世界观设定 / 风格规则：").strip() or "manual"

    type_name = input(
        "类型 character/world/plot/style/term/example/rule/general："
    ).strip() or "general"

    priority_raw = input("优先级，默认 1，数字越高越重要：").strip()

    try:
        priority = int(priority_raw) if priority_raw else 1
    except ValueError:
        priority = 1

    tags = input_tags()

    kb.add_documents(
        texts=[text],
        source_name=source,
        type=type_name,
        priority=priority,
        tags=tags
    )

    kb.save_to_file(file_path)


def view_kb_file():
    """
    查看某个知识库文件。
    """

    file_path = input("请输入知识库文件路径：").strip()

    if not file_path:
        print("路径不能为空。")
        return

    kb = KnowledgeBase()
    kb.load_from_file(file_path)
    kb.list_documents()


def load_kb_from_files(file_paths: List[str]) -> KnowledgeBase:
    """
    主文件用这个函数加载知识库。

    参数：
        file_paths:
            ["kb/characters.json", "kb/world.json"]

    返回：
        合并后的 KnowledgeBase
    """

    final_kb = KnowledgeBase()

    for file_path in file_paths:
        file_path = file_path.strip()

        if not file_path:
            continue

        temp_kb = KnowledgeBase()
        temp_kb.load_from_file(file_path)
        final_kb.extend(temp_kb)

    print(f"最终加载资料数量：{len(final_kb.documents)}")

    return final_kb


def load_kb_from_console() -> KnowledgeBase:
    """
    控制台手动输入路径加载知识库。

    例：
        kb/characters.json,kb/world.json,kb/style.json
    """

    raw = input("请输入要加载的知识库文件路径，多个文件用英文逗号分隔：").strip()

    if not raw:
        print("未输入路径，返回空知识库。")
        return KnowledgeBase()

    file_paths = [p.strip() for p in raw.split(",") if p.strip()]

    return load_kb_from_files(file_paths)


def test_search():
    """
    控制台测试检索。
    """

    kb = load_kb_from_console()

    query = input("输入测试检索任务：").strip()

    if not query:
        print("任务不能为空。")
        return

    docs = kb.search(query=query, max_docs=6)

    print("\n========== 检索结果 ==========")

    if not docs:
        print("没有检索到资料。")
        return

    for i, doc in enumerate(docs, start=1):
        print("=" * 50)
        print(f"结果：{i}")
        print(f"类型：{doc.type}")
        print(f"来源：{doc.source}")
        print(f"优先级：{doc.priority}")
        print(f"标签：{', '.join(doc.tags or [])}")
        print(f"内容：{doc.text}")


def knowledge_console_menu():
    """
    知识库管理菜单。

    这个文件单独运行时，会进入这个菜单。
    """

    while True:
        print("\n========== KnowledgeBase 控制台 ==========")
        print("1. 创建空知识库文件")
        print("2. 向知识库文件添加资料")
        print("3. 查看知识库文件")
        print("4. 加载知识库并测试检索")
        print("0. 退出")

        choice = input("请选择：").strip()

        if choice == "1":
            create_empty_kb_file()

        elif choice == "2":
            add_item_to_kb_file()

        elif choice == "3":
            view_kb_file()

        elif choice == "4":
            test_search()

        elif choice == "0":
            print("退出。")
            break

        else:
            print("无效选择。")


if __name__ == "__main__":
    knowledge_console_menu()