"""
示例数据生成脚本：
生成 AI/ML、Python 编程、大模型等主题的知识文档，
并写入默认知识库。

运行方式：
    python scripts/seed_knowledge.py
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import AsyncSessionLocal, engine, Base
from app.models import agent, conversation, knowledge  # noqa: F401 ensure tables exist
from app.services.knowledge_service import KnowledgeService
from app.schemas.knowledge import KnowledgeBaseCreate

# ---------------------------------------------------------------------------
# 知识文档列表
# ---------------------------------------------------------------------------

DOCS = [
    {
        "title": "大语言模型（LLM）基础介绍",
        "source": "内部文档",
        "text": """
# 大语言模型（LLM）基础

## 什么是大语言模型？

大语言模型（Large Language Model，LLM）是一类基于深度学习的自然语言处理模型，拥有数十亿乃至数千亿参数。这些模型通过在海量文本数据上进行预训练，学习语言的统计规律，从而具备强大的文本理解和生成能力。

代表性模型包括：
- OpenAI 的 GPT 系列（GPT-3、GPT-4、GPT-4o）
- Google 的 Gemini 系列
- Anthropic 的 Claude 系列
- Meta 的 LLaMA 系列
- 百度的文心一言、阿里的通义千问等国产模型

## LLM 的核心架构：Transformer

现代 LLM 几乎都基于 Transformer 架构，核心机制是**自注意力（Self-Attention）**。

自注意力机制允许模型在处理序列中的每个 token 时，考虑到整个上下文的信息，而不受距离限制。这解决了 RNN/LSTM 难以捕捉长距离依赖的问题。

### Transformer 的关键组件
1. **输入嵌入（Embedding）**：将 token 转换为向量表示
2. **位置编码（Positional Encoding）**：注入序列位置信息
3. **多头注意力（Multi-Head Attention）**：并行执行多组注意力计算
4. **前馈网络（Feed-Forward Network）**：对每个位置独立进行非线性变换
5. **层归一化（Layer Normalization）**：稳定训练过程

## 预训练与微调

LLM 的训练分为两个主要阶段：

### 1. 预训练（Pre-training）
在互联网规模的文本数据上，通过**自回归语言建模**目标训练：给定前文，预测下一个 token。这个过程让模型习得世界知识、语法规则和推理能力。

### 2. 微调（Fine-tuning）
在预训练模型基础上，针对特定任务或对齐人类偏好进行进一步训练：

- **指令微调（Instruction Tuning）**：让模型遵循人类指令
- **RLHF（基于人类反馈的强化学习）**：通过人类排名数据训练奖励模型，再用 PPO 优化 LLM
- **DPO（直接偏好优化）**：更简洁的替代 RLHF 的对齐方法

## 提示工程（Prompt Engineering）

提示工程是优化 LLM 输入以获得更好输出的技术：

- **零样本提示（Zero-shot）**：直接描述任务，不提供示例
- **少样本提示（Few-shot）**：在提示中包含几个示例
- **思维链（Chain-of-Thought，CoT）**：引导模型逐步推理
- **角色扮演（Role-playing）**：赋予模型特定身份以改变输出风格

## LLM 的局限性

1. **幻觉（Hallucination）**：模型可能自信地生成错误或虚构的信息
2. **知识截止（Knowledge Cutoff）**：模型知识有时间限制，无法获取最新信息
3. **上下文长度限制**：一次能处理的 token 数有上限
4. **偏见（Bias）**：训练数据中的偏见可能被模型学习
5. **推理成本高**：大模型推理需要大量计算资源
""",
    },
    {
        "title": "RAG（检索增强生成）技术详解",
        "source": "内部文档",
        "text": """
# 检索增强生成（RAG）技术

## 什么是 RAG？

检索增强生成（Retrieval-Augmented Generation，RAG）是一种将信息检索与语言生成相结合的技术框架。它在 LLM 生成回答之前，先从外部知识库中检索相关文档，然后将检索结果作为上下文提供给 LLM，从而提升回答的准确性和时效性。

RAG 由 Meta AI 于 2020 年在论文《Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks》中提出。

## 为什么需要 RAG？

| 问题 | RAG 解决方案 |
|------|-------------|
| LLM 知识截止 | 检索最新外部文档 |
| 幻觉问题 | 基于真实文档生成 |
| 领域知识不足 | 注入专业知识库 |
| 隐私/安全 | 知识留在本地，不需上传训练 |

## RAG 标准流程

### 离线索引阶段
1. **文档加载**：收集 PDF、Word、网页、数据库记录等
2. **文本切分（Chunking）**：将长文档按固定大小+重叠切分
3. **向量化（Embedding）**：使用嵌入模型将文本块转为稠密向量
4. **向量存储**：将向量和元数据存入向量数据库（FAISS、Chroma、Pinecone 等）

### 在线检索阶段
1. **用户提问** → 同样的嵌入模型将问题向量化
2. **向量相似度搜索**：在向量库中找 top-K 最相似块（余弦相似度或内积）
3. **上下文拼接**：将检索结果插入 LLM 的 prompt
4. **LLM 生成最终回答**

## 关键技术组件

### 嵌入模型（Embedding Model）
常用模型：
- OpenAI `text-embedding-3-small`（1536 维）、`text-embedding-3-large`（3072 维）
- 开源：BGE（北京智源）、E5、BGE-M3（多语言）
- 本地部署：Sentence-Transformers 库

### 向量数据库
- **FAISS**（Meta）：高效内存向量搜索，支持 IVF、HNSW 索引
- **Chroma**：轻量级、可持久化、支持过滤
- **Pinecone**：云托管，生产首选
- **Weaviate / Qdrant / Milvus**：企业级向量数据库

### 文本切分策略
- **固定大小切分**：简单但可能截断语义
- **句子/段落切分**：保留语义完整性
- **语义切分**：按主题变化切分（需语义相似度计算）
- **递归字符切分**（LangChain 默认）：按层级分隔符递归切分

## 高级 RAG 优化技术

### HyDE（假设文档嵌入）
先让 LLM 生成假设性答案，再用假设答案去检索，通常比直接用问题检索效果更好。

### 查询重写（Query Rewriting）
使用 LLM 将用户问题改写为更适合检索的形式（如扩展同义词、拆解子问题）。

### 重排序（Reranking）
检索到候选块后，使用专门的 Cross-Encoder 模型重新排序，精度高于向量搜索。

### 多路召回
同时使用向量检索（稠密）+ BM25 关键词检索（稀疏），然后用 RRF（倒数秩融合）合并结果，提高召回率。

### Self-RAG
让模型在生成过程中自主决定何时检索、是否使用检索结果，提高灵活性。

## RAG vs 微调

| 维度 | RAG | 微调 |
|------|-----|------|
| 知识更新 | 实时，改数据库即可 | 需要重新训练 |
| 成本 | 较低 | 较高 |
| 可解释性 | 可溯源到具体文档 | 黑盒 |
| 适合场景 | 知识密集型 Q&A | 特定任务风格/格式 |
| 推理延迟 | 增加检索时间 | 无额外延迟 |

实际场景中，RAG + 微调可以结合使用以获得最佳效果。
""",
    },
    {
        "title": "向量数据库与 FAISS 使用指南",
        "source": "内部文档",
        "text": """
# 向量数据库与 FAISS 使用指南

## 向量数据库基础

向量数据库专为高维向量的存储和相似度搜索设计，是 RAG 系统的核心组件。

### 相似度度量方法

**余弦相似度（Cosine Similarity）**：
```
cos(A, B) = (A · B) / (||A|| × ||B||)
```
值域 [-1, 1]，1 表示完全相似。适合语义相似度。

**内积（Inner Product）**：
对 L2 归一化向量，内积等价于余弦相似度。FAISS 的 IndexFlatIP 使用此方式。

**欧氏距离（L2 Distance）**：
距离越小越相似。FAISS 的 IndexFlatL2 使用此方式。

## FAISS 索引类型

### 精确搜索（暴力搜索）
- `IndexFlatL2`：L2 距离精确搜索
- `IndexFlatIP`：内积精确搜索，向量需 L2 归一化

适合小规模（<100万），查询慢但精度100%。

### 近似搜索（大规模）

**IVF（倒排文件索引）**：
- `IndexIVFFlat`：先用 K-Means 聚类，查询时只搜索最近的簇
- 参数：`nlist`（簇数），`nprobe`（查询时搜索的簇数）
- 需要训练阶段：`index.train(vectors)`

**HNSW（分层可导航小世界图）**：
- `IndexHNSWFlat`：图结构近似搜索，查询速度快
- 内存占用较大，不支持删除

### IDMap 包装
```python
quant = faiss.IndexFlatIP(dim)
index = faiss.IndexIDMap(quant)  # 允许自定义 ID（int64）
index.add_with_ids(vectors, ids)
```

## Python 使用示例

### 安装
```bash
pip install faiss-cpu  # CPU 版
# 或
pip install faiss-gpu  # GPU 版（需要 CUDA）
```

### 基本操作
```python
import faiss
import numpy as np

dim = 128
index = faiss.IndexFlatIP(dim)

# 添加向量（需 float32）
vectors = np.random.rand(1000, dim).astype('float32')
# L2 归一化
norms = np.linalg.norm(vectors, axis=1, keepdims=True)
vectors = vectors / norms
index.add(vectors)

# 搜索
query = vectors[0:1]  # shape (1, dim)
k = 5
scores, indices = index.search(query, k)
# scores: (1, k)，indices: (1, k)

# 持久化
faiss.write_index(index, "index.faiss")
index = faiss.read_index("index.faiss")
```

## 生产环境注意事项

1. **并发安全**：FAISS 读操作线程安全，写操作需加锁
2. **内存管理**：大规模向量需估算内存（1M × 1536维 × 4字节 ≈ 6GB）
3. **批量添加**：一次 add 多个向量比循环效率高
4. **定期重建**：频繁删除后应重建索引以回收内存
5. **GPU 加速**：faiss-gpu 可将搜索速度提升 10-100 倍
""",
    },
    {
        "title": "Python 异步编程（asyncio）最佳实践",
        "source": "内部文档",
        "text": """
# Python 异步编程（asyncio）最佳实践

## 核心概念

### 协程（Coroutine）
用 `async def` 定义的函数，返回协程对象。协程需要被事件循环（Event Loop）调度执行。

```python
async def fetch_data(url: str) -> str:
    async with httpx.AsyncClient() as client:
        resp = await client.get(url)
        return resp.text
```

### 事件循环（Event Loop）
asyncio 的核心，负责调度和运行协程。在 Python 3.10+ 中，可以直接用 `asyncio.run(main())`。

### await 关键字
在协程内部使用，暂停当前协程并将控制权交还事件循环，直到被等待的对象完成。

## 并发执行

### asyncio.gather：并发执行多个协程
```python
results = await asyncio.gather(
    fetch_data(url1),
    fetch_data(url2),
    fetch_data(url3),
)
# results 是按传入顺序的结果列表
```

### asyncio.create_task：创建任务（立即调度）
```python
task1 = asyncio.create_task(slow_operation())
task2 = asyncio.create_task(another_operation())
result1 = await task1
result2 = await task2
```

## 异步上下文管理器与迭代器

```python
# 异步上下文管理器
async with aiofiles.open("file.txt") as f:
    content = await f.read()

# 异步迭代器
async for chunk in async_generator():
    process(chunk)
```

## 常用异步库

| 场景 | 库 |
|------|-----|
| HTTP 请求 | httpx, aiohttp |
| 数据库（SQLAlchemy） | sqlalchemy[asyncio] + aiosqlite |
| 文件 I/O | aiofiles |
| Redis | redis.asyncio |
| WebSocket | websockets |

## FastAPI 中的异步

FastAPI 原生支持 async/await：

```python
@app.get("/items/{id}")
async def get_item(id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Item).where(Item.id == id))
    return result.scalar_one_or_none()
```

**注意**：如果路由函数是普通 `def`（而非 `async def`），FastAPI 会在线程池中运行它，避免阻塞事件循环。

## 常见陷阱

### 1. 在协程中调用阻塞代码
```python
# ❌ 错误：time.sleep 会阻塞事件循环
async def bad():
    time.sleep(1)

# ✅ 正确
async def good():
    await asyncio.sleep(1)
```

### 2. 在同步代码中调用协程
```python
# ❌ 错误
result = fetch_data(url)  # 只创建了协程对象，没有执行

# ✅ 正确
result = asyncio.run(fetch_data(url))  # 在新事件循环中运行
# 或在已有循环中：
result = await fetch_data(url)
```

### 3. 过度使用 gather 导致资源耗尽
用 `asyncio.Semaphore` 限制并发数：
```python
semaphore = asyncio.Semaphore(10)

async def limited_fetch(url):
    async with semaphore:
        return await fetch_data(url)

results = await asyncio.gather(*[limited_fetch(u) for u in urls])
```
""",
    },
    {
        "title": "Agent 与工具调用（Function Calling）",
        "source": "内部文档",
        "text": """
# AI Agent 与工具调用

## 什么是 AI Agent？

AI Agent 是能够感知环境、做出决策并执行行动的智能程序。与单纯的问答系统不同，Agent 具备：

1. **规划能力**：将复杂任务分解为子步骤
2. **工具使用**：调用外部工具（搜索、代码执行、API 等）
3. **记忆**：短期记忆（对话历史）+ 长期记忆（向量数据库）
4. **自主执行**：在一定自主程度下完成多步骤任务

## ReAct 框架

ReAct（Reasoning + Acting）是最流行的 Agent 框架，交替进行推理和行动：

```
Thought: 我需要查询某公司的当前股价
Action: search_web("某公司股票价格")
Observation: 当前价格为 XXX 元
Thought: 已获得价格，可以回答用户
Final Answer: 某公司当前股价为 XXX 元
```

## Function Calling（工具调用）

OpenAI 等模型原生支持 Function Calling，让 LLM 决定何时调用哪个函数：

### 定义工具
```python
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "获取指定城市的当前天气",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称，如'北京'"
                    }
                },
                "required": ["city"]
            }
        }
    }
]
```

### 处理工具调用
```python
response = client.chat.completions.create(
    model="gpt-4o",
    messages=messages,
    tools=tools,
    tool_choice="auto"
)

# 检查是否需要调用工具
if response.choices[0].finish_reason == "tool_calls":
    tool_call = response.choices[0].message.tool_calls[0]
    function_name = tool_call.function.name
    arguments = json.loads(tool_call.function.arguments)
    
    # 执行工具
    result = execute_tool(function_name, arguments)
    
    # 将结果加入对话并继续
    messages.append(response.choices[0].message)
    messages.append({
        "role": "tool",
        "tool_call_id": tool_call.id,
        "content": str(result)
    })
```

## 常用 Agent 工具类型

| 工具类别 | 示例 |
|---------|------|
| 搜索 | Web Search, Wikipedia |
| 代码执行 | Python REPL, Jupyter |
| 数据库查询 | SQL, MongoDB |
| 文件操作 | 读写文件、PDF 解析 |
| API 调用 | 天气、股票、地图 |
| 计算 | 计算器、单位换算 |
| 知识检索 | RAG（向量检索） |

## Multi-Agent 系统

多智能体系统中，不同 Agent 分工协作：

- **Orchestrator Agent**：分配任务、汇总结果
- **Specialist Agents**：专注于特定领域（代码、搜索、分析）
- **Critic Agent**：评价和纠正其他 Agent 的输出

代表框架：AutoGen、LangGraph、CrewAI。

## Agent 记忆系统

| 记忆类型 | 实现 | 特点 |
|---------|------|------|
| 短期（工作）记忆 | 对话历史列表 | 受 context window 限制 |
| 长期语义记忆 | 向量数据库（RAG） | 可扩展，基于相似度检索 |
| 长期事实记忆 | 结构化数据库 | 精确查询 |
| 程序性记忆 | 工具/技能库 | 可复用的动作序列 |
""",
    },
    {
        "title": "FastAPI 开发最佳实践",
        "source": "内部文档",
        "text": """
# FastAPI 开发最佳实践

## 项目结构

推荐采用分层架构：

```
app/
├── api/           # 路由层（只做参数收发）
│   └── v1/
│       └── endpoints/
├── services/      # 业务逻辑层
├── models/        # SQLAlchemy ORM 模型
├── schemas/       # Pydantic 验证模型
├── core/          # 配置、数据库、工具
└── utils/         # 通用工具函数
```

## 依赖注入

FastAPI 的 `Depends` 是做依赖注入的核心：

```python
# 数据库会话
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

# 路由中使用
@router.get("/items")
async def list_items(db: AsyncSession = Depends(get_db)):
    ...
```

## 异步 SQLAlchemy

```python
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

engine = create_async_engine("sqlite+aiosqlite:///./app.db", echo=False)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass
```

**查询示例**：
```python
from sqlalchemy import select

# 基本查询
result = await db.execute(select(User).where(User.id == user_id))
user = result.scalar_one_or_none()

# 关联加载
result = await db.execute(
    select(User)
    .options(selectinload(User.posts))
    .where(User.is_active == True)
)
users = result.scalars().all()
```

## 错误处理

```python
from fastapi import HTTPException

@router.get("/items/{id}")
async def get_item(id: str, db: AsyncSession = Depends(get_db)):
    item = await db.get(Item, id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

# 全局异常处理器
@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    return JSONResponse(status_code=400, content={"detail": str(exc)})
```

## 响应模型与数据验证

```python
class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=8)

class UserResponse(BaseModel):
    id: str
    username: str
    email: str
    created_at: datetime
    
    model_config = {"from_attributes": True}  # 允许从 ORM 对象创建

@router.post("/users", response_model=UserResponse, status_code=201)
async def create_user(data: UserCreate):
    ...
```

## 流式响应（SSE）

```python
from fastapi.responses import StreamingResponse

@router.post("/chat/stream")
async def stream_chat(request: ChatRequest):
    async def generate():
        async for chunk in llm.stream(request.message):
            yield f"data: {json.dumps({'content': chunk})}\\n\\n"
        yield "data: [DONE]\\n\\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")
```

## 性能优化建议

1. **使用连接池**：`create_async_engine` 默认有连接池
2. **避免 N+1 查询**：使用 `selectinload` 预加载关联
3. **索引字段**：常用查询字段加数据库索引
4. **缓存热点数据**：使用 Redis 缓存频繁读取的数据
5. **限制 response_model 字段**：避免序列化不必要的字段
6. **启用 gzip 压缩**：`app.add_middleware(GZipMiddleware, minimum_size=1000)`
""",
    },
    {
        "title": "Prompt 工程实用技巧",
        "source": "内部文档",
        "text": """
# Prompt 工程实用技巧

## 基本原则

### 1. 明确指令
清晰、具体地描述你希望模型执行的任务，避免歧义。

❌ 差: "帮我写个总结"  
✅ 好: "请用 3 句话总结以下文章的核心观点，使用中文，每句不超过 30 字"

### 2. 提供上下文
给予足够的背景信息，帮助模型理解任务的语境和目标受众。

### 3. 指定输出格式
明确说明期望的输出形式（列表、JSON、表格、代码等）。

```
请以 JSON 格式输出，包含如下字段：
{
  "title": "标题（string）",
  "summary": "摘要（string，100字以内）",
  "keywords": ["关键词1", "关键词2", ...]
}
```

### 4. 角色设定（System Prompt）
```
你是一位拥有 10 年经验的 Python 高级工程师，专注于性能优化和代码质量。
回答应简洁专业，直接给出最佳实践建议。
```

## 思维链（Chain-of-Thought）技巧

### 零样本 CoT
在提示末尾添加 "让我们一步步思考（Let's think step by step）" 触发推理链。

### 少样本 CoT
```
问题: 小明有 3 个苹果，小红给了他 5 个，然后他吃掉了 2 个，问还剩几个？
思路: 初始 3 个 → 加 5 后有 8 个 → 吃掉 2 后剩 6 个
答案: 6 个

问题: [新问题]
思路:
```

## 减少幻觉的技巧

1. **限制知识范围**：
   ```
   请只根据以下文档回答问题，如果文档中没有相关信息，请回答"我不知道"。
   文档：[...]
   ```

2. **要求引用来源**：
   ```
   回答时请标注信息来源于哪一段文档。
   ```

3. **不确定时声明**：
   ```
   如果你对某个信息不确定，请明确说明"我不确定"，不要猜测。
   ```

## 结构化输出技巧

### 使用 XML 标签
```
请分析以下代码，并在对应标签中给出你的分析：
<bugs>发现的 Bug</bugs>
<suggestions>改进建议</suggestions>
<score>代码质量评分（1-10）</score>
```

### JSON Mode
OpenAI、Anthropic 等模型支持 JSON Mode，确保输出合法 JSON：
```python
response = client.chat.completions.create(
    model="gpt-4o",
    messages=messages,
    response_format={"type": "json_object"}
)
```

## 多轮对话管理

- **保持对话历史**：将完整历史传给模型以保持上下文
- **压缩历史**：上下文过长时，可让 LLM 先总结历史再继续对话
- **系统提示刷新**：长对话后重申关键约束

## 高级技术

### Self-Consistency
同一问题多次采样（temperature > 0），取多数答案，提高可靠性。

### Prompt Chaining
将复杂任务拆分为多个步骤，前一步输出作为后一步输入。例如：
1. 提取关键信息 → 2. 验证信息 → 3. 生成最终输出

### Constitutional AI（Anthropic 方法）
给模型一套原则（Constitution），让其自我批评和修正输出。
""",
    },
]

KB_NAME = "AgentFlow 技术知识库"
KB_DESC = "包含 AI/LLM、RAG、向量数据库、Python 异步编程和 Agent 开发相关的技术文档"


async def main():
    # 确保表存在
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        svc = KnowledgeService(session)

        # 检查是否已存在
        existing = await svc.list_kbs()
        for kb in existing:
            if kb.name == KB_NAME:
                print(f"知识库 '{KB_NAME}' 已存在（ID: {kb.id}），跳过创建。")
                print("如需重置，请先在应用中删除该知识库。")
                return

        # 创建知识库
        kb = await svc.create_kb(KnowledgeBaseCreate(name=KB_NAME, description=KB_DESC))
        print(f"✅ 创建知识库: {KB_NAME} (ID: {kb.id})")

        # 添加文档
        for i, doc in enumerate(DOCS, 1):
            d = await svc.add_document_from_text(
                kb_id=kb.id,
                title=doc["title"],
                text=doc["text"],
                source=doc["source"],
            )
            print(f"  [{i}/{len(DOCS)}] 已索引: {doc['title']} ({d.chunk_count} 个块)")

        await session.commit()
        print(f"\n🎉 知识库构建完成！共 {len(DOCS)} 篇文档，知识库 ID: {kb.id}")
        print("现在你可以在聊天时选择该知识库，体验 RAG 问答。")


if __name__ == "__main__":
    asyncio.run(main())
