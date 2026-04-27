# kb_importer.py
"""
批量 Word 导入器

功能：
1. 扫描指定 docs 文件夹
2. 读取所有 .docx 文件
3. 提取正文
4. 自动切块
5. 自动提取关键词作为 tags
6. 根据文件夹名猜测 type
7. 输出为 knowledge_base.py 可加载的 JSON 文件

使用：
    python kb_importer.py
"""

import os
import json
import re
from dataclasses import asdict
from typing import List

import jieba.analyse
from docx import Document

from agentWrite.knowlageBase import KnowledgeItem

# =========================
# 配置区
# =========================

# Word 文件所在目录
INPUT_DOCS_DIR = "docs"

# 输出知识库 JSON
OUTPUT_KB_FILE = "kb/imported_kb.json"

# 每个切块大概多少字
CHUNK_SIZE = 800

# 相邻切块重叠多少字，防止上下文断裂
CHUNK_OVERLAP = 120

# 每个切块自动提取多少个关键词
KEYWORD_TOP_K = 8


# 文件夹名 → 知识类型
FOLDER_TYPE_MAP = {
    "characters": "character",
    "character": "character",
    "人物": "character",
    "人物设定": "character",

    "world": "world",
    "世界观": "world",
    "设定": "world",
    "道具": "world",
    "地点": "world",

    "plot": "plot",
    "剧情": "plot",
    "剧情节点": "plot",

    "style": "style",
    "文风": "style",
    "风格": "style",

    "rules": "rule",
    "rule": "rule",
    "规则": "rule",
    "硬规则": "rule",

    "examples": "example",
    "example": "example",
    "样例": "example",

    "terms": "term",
    "term": "term",
    "术语": "term",
}


# 类型 → 默认优先级
TYPE_PRIORITY_MAP = {
    "rule": 10,
    "character": 9,
    "plot": 8,
    "world": 7,
    "style": 7,
    "term": 6,
    "example": 5,
    "general": 1,
}


# =========================
# 读取 Word
# =========================

def read_docx_text(file_path: str) -> str:
    """
    读取 docx 正文。

    注意：
    - 读取段落
    - 也简单读取表格单元格
    - 图片、批注、复杂格式先不处理
    """

    document = Document(file_path)

    parts = []

    # 读取普通段落
    for para in document.paragraphs:
        text = para.text.strip()
        if text:
            parts.append(text)

    # 读取表格内容
    for table in document.tables:
        for row in table.rows:
            cells = []
            for cell in row.cells:
                cell_text = cell.text.strip()
                if cell_text:
                    cells.append(cell_text)

            if cells:
                parts.append(" | ".join(cells))

    return "\n".join(parts)


# =========================
# 文本清洗
# =========================

def clean_text(text: str) -> str:
    """
    简单清洗文本。
    """

    text = text.replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)

    return text.strip()


# =========================
# 文本切块
# =========================

def split_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """
    按字符数切块。

    第一版先用字符切块，不用复杂分句。
    对中文资料够用。

    chunk_size:
        每块最大长度

    overlap:
        上一块和下一块重叠长度
    """

    text = text.strip()

    if not text:
        return []

    chunks = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= text_len:
            break

        start = max(0, end - overlap)

    return chunks


# =========================
# 自动提取关键词
# =========================

def extract_keywords(text: str, top_k: int = KEYWORD_TOP_K) -> List[str]:
    """
    用 jieba 提取关键词。

    后面你可以换成：
    - KeyBERT
    - 大模型提取
    - 你自己的角色名/术语表匹配
    """

    keywords = jieba.analyse.extract_tags(
        text,
        topK=top_k,
        withWeight=False
    )

    # 清理太短的词
    keywords = [
        kw.strip()
        for kw in keywords
        if kw.strip() and len(kw.strip()) >= 2
    ]

    return keywords


# =========================
# 根据路径猜 type
# =========================

def guess_type_from_path(file_path: str) -> str:
    """
    根据文件夹名猜测知识类型。

    例如：
        docs/characters/齐欣然.docx → character
        docs/world/蓝玫瑰钥匙.docx → world
    """

    parts = os.path.normpath(file_path).split(os.sep)

    for part in parts:
        key = part.strip()
        if key in FOLDER_TYPE_MAP:
            return FOLDER_TYPE_MAP[key]

    return "general"


# =========================
# 根据 type 给 priority
# =========================

def get_priority_by_type(type_name: str) -> int:
    return TYPE_PRIORITY_MAP.get(type_name, 1)


# =========================
# 生成 KnowledgeItem
# =========================

def build_items_from_docx(file_path: str) -> List[KnowledgeItem]:
    """
    单个 docx → 多条 KnowledgeItem。
    """

    raw_text = read_docx_text(file_path)
    text = clean_text(raw_text)

    if not text:
        print(f"跳过空文件：{file_path}")
        return []

    type_name = guess_type_from_path(file_path)
    priority = get_priority_by_type(type_name)

    file_name = os.path.basename(file_path)
    source_name = file_path.replace("\\", "/")

    chunks = split_text(text)

    items = []

    for index, chunk in enumerate(chunks, start=1):
        keywords = extract_keywords(chunk)

        # 把文件名也塞进 tag，方便角色名/道具名命中
        name_without_ext = os.path.splitext(file_name)[0]
        tags = list(dict.fromkeys([name_without_ext] + keywords))

        item = KnowledgeItem(
            text=chunk,
            source=f"{source_name}#chunk-{index}",
            type=type_name,
            priority=priority,
            tags=tags
        )

        items.append(item)

    return items


# =========================
# 扫描 Word 文件
# =========================

def scan_docx_files(root_dir: str) -> List[str]:
    """
    递归扫描所有 .docx 文件。
    """

    results = []

    for root, dirs, files in os.walk(root_dir):
        for file in files:
            # 跳过 Word 临时文件
            if file.startswith("~$"):
                continue

            if file.lower().endswith(".docx"):
                results.append(os.path.join(root, file))

    return results


# =========================
# 保存 JSON
# =========================

def save_items_to_json(items: List[KnowledgeItem], output_file: str):
    """
    保存为 knowledge_base.py 可读取的 JSON。
    """

    folder = os.path.dirname(output_file)

    if folder:
        os.makedirs(folder, exist_ok=True)

    data = [asdict(item) for item in items]

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"\n已生成知识库：{output_file}")
    print(f"资料条数：{len(items)}")


# =========================
# 主流程
# =========================

def import_docx_folder(input_dir: str = INPUT_DOCS_DIR, output_file: str = OUTPUT_KB_FILE):
    """
    批量导入入口。
    """

    files = scan_docx_files(input_dir)

    if not files:
        print(f"没有找到 docx 文件：{input_dir}")
        return

    all_items = []

    print(f"找到 {len(files)} 个 docx 文件。")

    for file_path in files:
        print(f"正在处理：{file_path}")

        try:
            items = build_items_from_docx(file_path)
            all_items.extend(items)
        except Exception as e:
            print(f"处理失败：{file_path}")
            print(f"错误：{e}")

    save_items_to_json(all_items, output_file)


if __name__ == "__main__":
    import_docx_folder()