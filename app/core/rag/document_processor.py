"""
文档处理器：将原始文本切分为固定大小的 chunk，支持重叠。
支持纯文本、Markdown、简单 PDF（pdfplumber 可选）。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class TextChunk:
    """被切分后的文本块及其元数据。"""
    text: str
    chunk_index: int
    doc_id: str
    doc_title: str = ""
    source: str = ""
    metadata: dict = field(default_factory=dict)


class DocumentProcessor:
    """
    将文档文本切分为固定大小的块（chunk），支持：
    - 按句子/段落边界切分（软边界）
    - 固定字符数硬截断
    - 相邻 chunk 重叠（overlap）
    """

    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 64):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    # ------------------------------------------------------------------
    # 入口
    # ------------------------------------------------------------------
    def process(
        self,
        text: str,
        doc_id: str,
        doc_title: str = "",
        source: str = "",
        extra_metadata: Optional[dict] = None,
    ) -> List[TextChunk]:
        text = self._clean_text(text)
        raw_chunks = self._split_text(text)
        chunks: List[TextChunk] = []
        for i, chunk_text in enumerate(raw_chunks):
            chunks.append(
                TextChunk(
                    text=chunk_text,
                    chunk_index=i,
                    doc_id=doc_id,
                    doc_title=doc_title,
                    source=source,
                    metadata=extra_metadata or {},
                )
            )
        return chunks

    # ------------------------------------------------------------------
    # 文件内容提取
    # ------------------------------------------------------------------
    @staticmethod
    def extract_text_from_file(content: bytes, filename: str) -> str:
        """从上传的文件字节中提取纯文本。"""
        fname = filename.lower()
        if fname.endswith(".txt") or fname.endswith(".md") or fname.endswith(".markdown"):
            return content.decode("utf-8", errors="replace")
        if fname.endswith(".pdf"):
            return DocumentProcessor._extract_pdf(content)
        # 兜底按 UTF-8 解析
        return content.decode("utf-8", errors="replace")

    @staticmethod
    def _extract_pdf(content: bytes) -> str:
        try:
            import io
            import pdfplumber  # type: ignore
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                pages = [p.extract_text() or "" for p in pdf.pages]
            return "\n\n".join(pages)
        except ImportError:
            # pdfplumber 未安装，返回占位符
            return "[PDF 内容（需安装 pdfplumber 解析）]"
        except Exception as e:
            return f"[PDF 解析失败: {e}]"

    # ------------------------------------------------------------------
    # 内部
    # ------------------------------------------------------------------
    @staticmethod
    def _clean_text(text: str) -> str:
        # 去除多余空白行
        text = re.sub(r"\n{3,}", "\n\n", text)
        # 去除行尾空格
        text = "\n".join(line.rstrip() for line in text.splitlines())
        return text.strip()

    def _split_text(self, text: str) -> List[str]:
        """优先在段落/句子边界切分，超长则硬截。"""
        # 先按段落切
        paragraphs = re.split(r"\n\n+", text)
        chunks: List[str] = []
        current = ""

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            if len(current) + len(para) + 1 <= self.chunk_size:
                current = (current + "\n\n" + para).strip() if current else para
            else:
                if current:
                    chunks.append(current)
                # para 本身可能超过 chunk_size
                if len(para) > self.chunk_size:
                    chunks.extend(self._hard_split(para))
                    current = ""
                else:
                    current = para

        if current:
            chunks.append(current)

        # 加入 overlap
        return self._apply_overlap(chunks)

    def _hard_split(self, text: str) -> List[str]:
        """按字符数硬截断。"""
        result = []
        step = self.chunk_size - self.chunk_overlap
        for i in range(0, len(text), max(step, 1)):
            result.append(text[i : i + self.chunk_size])
        return result

    def _apply_overlap(self, chunks: List[str]) -> List[str]:
        if self.chunk_overlap <= 0 or len(chunks) < 2:
            return chunks
        result = [chunks[0]]
        for i in range(1, len(chunks)):
            prev_tail = chunks[i - 1][-self.chunk_overlap :]
            merged = prev_tail + " " + chunks[i]
            result.append(merged[: self.chunk_size + self.chunk_overlap])
        return result
