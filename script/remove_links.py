import re
import sys
from pathlib import Path

def remove_markdown_parens(text: str) -> str:
    """
    Remove any (...) that contains at least one markdown link [text](url).
    """
    # 匹配包含 markdown 链接的括号整体
    pattern = r'\([^()]*\[[^\]]+\]\([^)]+\)[^()]*\)'
    return re.sub(pattern, '', text)

def process_file(input_path: str, output_path: str):
    input_file = Path(input_path)
    output_file = Path(output_path)

    if not input_file.exists():
        print(f"❌ 输入文件不存在: {input_file}")
        sys.exit(1)

    text = input_file.read_text(encoding="utf-8")
    cleaned = remove_markdown_parens(text)
    output_file.write_text(cleaned, encoding="utf-8")
    print(f"✅ 处理完成，输出到: {output_file}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("用法: python remove_links.py input.md output.md")
        sys.exit(1)

    process_file(sys.argv[1], sys.argv[2])


