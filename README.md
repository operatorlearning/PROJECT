# AgentFlow

<p align="center">
  <strong>🤖 AI Agent 智能编排平台</strong><br>
  构建、管理和运行多类型 AI Agent，集成 RAG 知识库、工作流引擎与可扩展工具系统
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-blue?logo=python" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-18-61DAFB?logo=react" alt="React">
  <img src="https://img.shields.io/badge/TypeScript-5.6-3178C6?logo=typescript" alt="TypeScript">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License">
</p>

---

## 📖 项目简介

AgentFlow 是一个全栈 AI Agent 编排平台，支持多种 Agent 类型（对话型、工具调用型、RAG 增强型），内置 DAG 工作流引擎和向量知识库，可对接 OpenAI / Anthropic 及任意 OpenAI 兼容接口。未配置 API Key 时自动进入**演示模式**，方便快速体验全部界面功能。

## ✨ 核心功能

| 模块 | 说明 | 状态 |
|------|------|------|
| 💬 **智能对话** | 多轮对话、流式输出、会话管理、消息持久化 | ✅ 已完成 |
| 🤖 **Agent 管理** | 创建 / 配置 Agent，自定义系统提示词、模型、温度等参数 | ✅ 已完成 |
| 🛠️ **工具调用** | ReAct 多轮工具循环，LLM 自主决策调用时机，单轮多工具并行 | ✅ 已完成 |
| 📚 **知识库 (RAG)** | 文档上传 → 分块 → 向量化 → FAISS 检索 → 增强回答 | ✅ 已完成 |
| 🔀 **工作流引擎** | DAG 可视化编排，支持 LLM / 条件 / 代码 / 知识检索等节点 | ✅ 已完成 |
| 🎭 **演示模式** | 未配置 API Key 时自动降级，界面可正常使用 | ✅ 已完成 |

## 🏗️ 系统架构

```
┌──────────────────────────────────────────────────┐
│                   前端 (React + TypeScript)        │
│   对话界面 │ Agent 管理 │ 知识库管理 │ 工作流编辑   │
└────────────────────────┬─────────────────────────┘
                         │ REST API
┌────────────────────────▼─────────────────────────┐
│               FastAPI 后端 (Python)                │
│  ┌───────────────────────────────────────────┐    │
│  │            Agent 编排层                     │    │
│  │  BaseAgent │ FunctionCallingAgent │ RAGAgent│    │
│  └─────┬────────────┬───────────────┬────────┘    │
│        │            │               │             │
│  ┌─────▼─────┐ ┌────▼────┐ ┌───────▼──────┐      │
│  │ LLM Client│ │工具注册  │ │ RAG Pipeline │      │
│  │ OpenAI /  │ │天气/时间 │ │ 分块→嵌入→   │      │
│  │ Anthropic │ │计算器/… │ │ FAISS 检索   │      │
│  └───────────┘ └─────────┘ └──────────────┘      │
│                                                   │
│  ┌────────────────────────────────────────────┐   │
│  │           工作流引擎 (DAG)                   │   │
│  │  Start → LLM → Condition → Code → Output   │   │
│  └────────────────────────────────────────────┘   │
│                                                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────────┐    │
│  │ SQLite   │  │  FAISS   │  │ 对话记忆缓冲  │    │
│  │ 持久存储 │  │ 向量存储 │  │              │    │
│  └──────────┘  └──────────┘  └──────────────┘    │
└──────────────────────────────────────────────────┘
```

## 🛠️ 技术栈

| 层 | 技术 |
|----|------|
| **后端框架** | FastAPI · Uvicorn · Pydantic · SQLAlchemy (async) |
| **数据存储** | SQLite (aiosqlite) · FAISS (向量检索) · Alembic (迁移) |
| **AI / LLM** | OpenAI SDK · Anthropic SDK · LangChain · TikToken |
| **RAG 管道** | 文档分块 · OpenAI Embedding (1536d) / 本地 TF-IDF 降级 (256d) · FAISS IndexFlatIP |
| **前端框架** | React 18 · TypeScript · Vite · Tailwind CSS |
| **状态管理** | Zustand · TanStack React Query |
| **前端 UI** | Lucide Icons · React Hot Toast · React Markdown (GFM) |

## 🤖 Agent 类型

| 类型 | 说明 |
|------|------|
| **BaseAgent** | 基础对话 Agent，支持自定义系统提示词、温度控制、流式输出 |
| **FunctionCallingAgent** | ReAct 风格工具调用 Agent，LLM 自主决策调用时机，最多 10 轮工具循环，返回完整调用链路 |
| **RAGAgent** | 知识增强 Agent，查询前自动从关联知识库检索 Top-K 相关片段，注入上下文后回答 |

> Agent 类型由系统根据配置自动路由：绑定工具 → FunctionCallingAgent | 绑定知识库 → RAGAgent | 其他 → BaseAgent

## 🔧 内置工具

| 工具 | 功能 |
|------|------|
| `get_weather` | 城市天气查询（wttr.in API + 模拟降级） |
| `get_current_time` | 当前日期时间查询（支持时区） |
| `calculator` | 数学表达式安全计算（四则运算 / 三角函数 / 对数等） |

## 📚 RAG 知识库流程

```
文档上传 (.txt / .md / .pdf)
    ↓
DocumentProcessor 智能分块 (512 字符 / 64 字符重叠)
    ↓
EmbeddingService 向量化
  ├─ OpenAI text-embedding-3-small (1536 维)
  └─ 本地 TF-IDF + SVD 降级 (256 维)
    ↓
FaissVectorStore 持久化 (每个知识库独立索引)
    ↓
RAGRetriever 多库聚合检索 → Top-K 相关片段 → 注入 LLM 上下文
```

## 🔀 工作流节点类型

| 节点 | 说明 |
|------|------|
| **Start** | 流程入口 |
| **LLM** | 调用大模型推理，支持模板变量 `{{input}}` 替换 |
| **Knowledge Retrieval** | 从知识库检索相关片段 |
| **Condition** | 条件分支（contains / equals / length_gt 等） |
| **Code** | 文本变换（模板 / 大小写转换 / 字数统计等） |
| **Output** | 最终输出 |

## 🚀 快速开始

### 前提条件

- **Python 3.10+**（推荐 Conda 管理）
- **Node.js 18+**

### 一键启动

```powershell
.\start.ps1
```

> 脚本自动安装依赖并同时启动前后端服务。

### 手动启动

**后端**

```powershell
pip install -r requirements.txt
python run.py
# API 文档: http://localhost:8001/docs
```

**前端**

```powershell
npm install
npm run dev
# 界面: http://localhost:5173
```

## ⚙️ 配置

在项目根目录创建 `.env` 文件：

```env
# LLM 配置
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
DEFAULT_MODEL=gpt-4o-mini

# Anthropic (可选)
ANTHROPIC_API_KEY=sk-ant-your-key-here

# 数据库 (默认 SQLite)
DATABASE_URL=sqlite+aiosqlite:///./agentflow.db

# 向量存储路径
VECTOR_STORE_PATH=./data/vector_store
```

> 💡 未配置 `OPENAI_API_KEY` 时，系统自动进入**演示模式**——界面功能全部可用，AI 回复为模拟内容，嵌入降级为本地 TF-IDF 方案。

## 🌐 API 端点

| 路径 | 说明 |
|------|------|
| `GET /` | 服务信息 |
| `GET /health` | 健康检查 |
| `POST /api/v1/chat/*` | 对话相关接口 |
| `GET/POST /api/v1/agents/*` | Agent CRUD |
| `GET/POST /api/v1/knowledge/*` | 知识库管理 |
| `POST /api/v1/workflow/*` | 工作流执行 |

完整 API 文档启动后访问：**http://localhost:8001/docs**

## 📁 项目结构

```
agentflow/
├── app/                        # 后端主目录
│   ├── main.py                 # FastAPI 应用入口
│   ├── api/v1/endpoints/       # API 路由层
│   │   ├── agents.py           # Agent 管理接口
│   │   ├── chat.py             # 对话接口
│   │   ├── knowledge.py        # 知识库接口
│   │   └── workflow.py         # 工作流接口
│   ├── core/                   # 核心逻辑
│   │   ├── agents/             # Agent 实现 (Base/FunctionCalling/RAG)
│   │   ├── llm/                # LLM 客户端封装
│   │   ├── rag/                # RAG 管道 (分块/嵌入/向量存储/检索)
│   │   ├── tools/              # 工具系统 (注册/内置工具)
│   │   ├── workflow/           # 工作流 DAG 引擎
│   │   └── memory/             # 对话记忆缓冲
│   ├── models/                 # SQLAlchemy 数据模型
│   ├── schemas/                # Pydantic 请求/响应模式
│   └── services/               # 业务逻辑层
├── src/                        # 前端主目录
│   ├── app/                    # 页面组件
│   │   ├── chat/               # 对话页
│   │   ├── agents/             # Agent 管理页
│   │   ├── knowledge/          # 知识库页
│   │   └── workflow/           # 工作流编辑页
│   ├── components/             # UI 组件
│   ├── services/               # API 调用层
│   ├── store/                  # 状态管理 (Zustand)
│   └── types/                  # TypeScript 类型定义
├── data/vector_store/          # FAISS 向量索引存储
├── alembic/                    # 数据库迁移
├── scripts/                    # 工具脚本
├── requirements.txt            # Python 依赖
├── package.json                # Node.js 依赖
├── start.ps1                   # 一键启动脚本
└── .env                        # 环境变量配置
```

## 📜 License

MIT
