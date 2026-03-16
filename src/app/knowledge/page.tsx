'use client'

import { useState, useCallback, useRef } from 'react'
import { Upload, Trash2, FileText, Search, X, AlertCircle, Loader2 } from 'lucide-react'
import { cn } from '@/utils/cn'
import {
  type KnowledgeBase,
  type KnowledgeDocument,
  type SearchResultItem,
  knowledgeApi,
} from '@/services/api'

// ---- Upload Drop Zone ----
function DropZone({
  kbId,
  onSuccess,
}: {
  kbId: string
  onSuccess: (doc: KnowledgeDocument) => void
}) {
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const upload = useCallback(
    async (file: File) => {
      setUploading(true)
      setError(null)
      try {
        const { data } = await knowledgeApi.uploadDocument(kbId, file)
        onSuccess(data)
      } catch (e: any) {
        setError(e.response?.data?.detail || e.message || '上传失败')
      } finally {
        setUploading(false)
      }
    },
    [kbId, onSuccess],
  )

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files[0]
    if (file) upload(file)
  }

  return (
    <div
      className={cn(
        'border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-colors',
        dragging ? 'border-primary-400 bg-primary-50' : 'border-gray-200 hover:border-primary-300',
        uploading && 'pointer-events-none opacity-60',
      )}
      onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      onClick={() => inputRef.current?.click()}
    >
      <input
        ref={inputRef}
        type="file"
        accept=".txt,.md,.markdown,.pdf"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0]
          if (file) upload(file)
          e.target.value = ''
        }}
      />
      {uploading ? (
        <div className="flex flex-col items-center gap-2 text-primary-500">
          <Loader2 className="w-8 h-8 animate-spin" />
          <span className="text-sm">正在解析并向量化…</span>
        </div>
      ) : (
        <div className="flex flex-col items-center gap-2 text-gray-400">
          <Upload className="w-8 h-8" />
          <p className="text-sm font-medium">拖放或点击上传</p>
          <p className="text-xs">支持 .txt .md .pdf</p>
        </div>
      )}
      {error && (
        <p className="mt-2 text-xs text-red-500 flex items-center justify-center gap-1">
          <AlertCircle className="w-3.5 h-3.5" />
          {error}
        </p>
      )}
    </div>
  )
}

// ---- Document List ----
function DocumentList({
  documents,
  onDelete,
}: {
  documents: KnowledgeDocument[]
  onDelete: (docId: string) => void
}) {
  if (!documents.length) {
    return (
      <p className="text-sm text-gray-400 text-center py-4">暂无文档，上传后将在此显示</p>
    )
  }
  return (
    <ul className="space-y-2">
      {documents.map((doc) => (
        <li
          key={doc.id}
          className="flex items-center justify-between gap-3 px-3 py-2 bg-gray-50 rounded-lg group"
        >
          <FileText className="w-4 h-4 text-primary-400 shrink-0" />
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-gray-700 truncate">{doc.title}</p>
            <p className="text-xs text-gray-400">
              {doc.chunk_count} 个块 · {doc.source}
            </p>
          </div>
          <button
            className="opacity-0 group-hover:opacity-100 p-1 rounded hover:bg-red-50 text-red-400 transition-all"
            onClick={() => onDelete(doc.id)}
            title="删除文档"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </li>
      ))}
    </ul>
  )
}

// ---- Search Panel ----
function SearchPanel({ kbIds }: { kbIds: string[] }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<SearchResultItem[]>([])
  const [loading, setLoading] = useState(false)
  const [searched, setSearched] = useState(false)

  const search = async () => {
    if (!query.trim()) return
    setLoading(true)
    setSearched(true)
    try {
      const { data } = await knowledgeApi.search({ query, kb_ids: kbIds, top_k: 6 })
      setResults(data.results)
    } catch {
      setResults([])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        <input
          className="flex-1 input-base text-sm"
          placeholder="输入关键词或问题，语义搜索知识库…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && search()}
        />
        <button
          className="btn-primary px-4 flex items-center gap-1.5 text-sm"
          onClick={search}
          disabled={loading || !query.trim()}
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
          搜索
        </button>
      </div>

      {searched && (
        <div className="space-y-2">
          {results.length === 0 ? (
            <p className="text-sm text-gray-400 text-center py-4">未找到相关内容</p>
          ) : (
            results.map((r, i) => (
              <div
                key={i}
                className="p-3 bg-white border border-gray-100 rounded-xl shadow-sm space-y-1"
              >
                <div className="flex items-center justify-between">
                  <p className="text-xs font-semibold text-primary-600">{r.doc_title}</p>
                  <span className="text-xs text-gray-400 font-mono">{(r.score * 100).toFixed(1)}%</span>
                </div>
                <p className="text-sm text-gray-700 leading-relaxed line-clamp-4">{r.text}</p>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  )
}

// ---- Main Page ----
export default function KnowledgePage() {
  const [kbs, setKbs] = useState<KnowledgeBase[]>([])
  const [selectedKb, setSelectedKb] = useState<KnowledgeBase | null>(null)
  const [loading, setLoading] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [newKbName, setNewKbName] = useState('')
  const [creating, setCreating] = useState(false)
  const [activeTab, setActiveTab] = useState<'documents' | 'search'>('documents')

  const fetchKbs = useCallback(async () => {
    setLoading(true)
    try {
      const { data } = await knowledgeApi.listKbs()
      setKbs(data)
      if (data.length > 0 && !selectedKb) {
        setSelectedKb(data[0])
      }
    } finally {
      setLoading(false)
      setLoaded(true)
    }
  }, [selectedKb])

  // Lazy load on first render
  if (!loaded && !loading) {
    fetchKbs()
  }

  const createKb = async () => {
    if (!newKbName.trim()) return
    setCreating(true)
    try {
      const { data } = await knowledgeApi.createKb({ name: newKbName.trim(), description: '' })
      setKbs((prev) => [data, ...prev])
      setSelectedKb(data)
      setNewKbName('')
    } finally {
      setCreating(false)
    }
  }

  const deleteKb = async (kbId: string) => {
    if (!confirm('确认删除该知识库？所有文档和向量索引将被清除。')) return
    await knowledgeApi.deleteKb(kbId)
    setKbs((prev) => prev.filter((k) => k.id !== kbId))
    if (selectedKb?.id === kbId) {
      setSelectedKb(kbs.find((k) => k.id !== kbId) ?? null)
    }
  }

  const deleteDoc = async (docId: string) => {
    if (!selectedKb) return
    if (!confirm('确认删除该文档？')) return
    await knowledgeApi.deleteDocument(selectedKb.id, docId)
    setSelectedKb((prev) =>
      prev ? { ...prev, documents: prev.documents.filter((d) => d.id !== docId) } : null,
    )
    setKbs((prev) =>
      prev.map((k) =>
        k.id === selectedKb.id
          ? { ...k, documents: k.documents.filter((d) => d.id !== docId) }
          : k,
      ),
    )
  }

  const onDocAdded = (doc: KnowledgeDocument) => {
    setSelectedKb((prev) =>
      prev ? { ...prev, documents: [...prev.documents, doc] } : null,
    )
    setKbs((prev) =>
      prev.map((k) =>
        k.id === selectedKb?.id ? { ...k, documents: [...k.documents, doc] } : k,
      ),
    )
  }

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="border-b border-gray-200 px-6 py-4 bg-white flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-gray-900">知识库</h1>
          <p className="text-sm text-gray-500 mt-0.5">管理文档，为 Agent 提供 RAG 检索能力</p>
        </div>
      </div>

      <div className="flex-1 overflow-hidden flex">
        {/* Left: KB list */}
        <aside className="w-64 border-r border-gray-200 bg-white flex flex-col shrink-0">
          {/* Create KB */}
          <div className="p-3 border-b border-gray-100">
            <div className="flex gap-2">
              <input
                className="flex-1 input-base text-sm py-1.5"
                placeholder="新建知识库名称"
                value={newKbName}
                onChange={(e) => setNewKbName(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && createKb()}
              />
              <button
                className="btn-primary px-3 py-1.5 text-sm"
                onClick={createKb}
                disabled={creating || !newKbName.trim()}
              >
                {creating ? '…' : '创建'}
              </button>
            </div>
          </div>

          {/* KB list */}
          <div className="flex-1 overflow-y-auto p-2 space-y-1">
            {loading && <p className="text-sm text-gray-400 text-center py-4">加载中…</p>}
            {!loading && kbs.length === 0 && (
              <p className="text-sm text-gray-400 text-center py-4">暂无知识库</p>
            )}
            {kbs.map((kb) => (
              <div
                key={kb.id}
                className={cn(
                  'flex items-center justify-between px-3 py-2 rounded-lg cursor-pointer group transition-colors',
                  selectedKb?.id === kb.id
                    ? 'bg-primary-50 text-primary-700'
                    : 'hover:bg-gray-50 text-gray-700',
                )}
                onClick={() => setSelectedKb(kb)}
              >
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium truncate">{kb.name}</p>
                  <p className="text-xs text-gray-400">{kb.documents.length} 篇文档</p>
                </div>
                <button
                  className="opacity-0 group-hover:opacity-100 p-1 rounded hover:bg-red-50 text-red-400 shrink-0"
                  onClick={(e) => { e.stopPropagation(); deleteKb(kb.id) }}
                  title="删除知识库"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        </aside>

        {/* Right: documents / search */}
        <main className="flex-1 overflow-y-auto p-6 space-y-5">
          {!selectedKb ? (
            <div className="text-center text-gray-400 mt-16">
              <FileText className="w-12 h-12 mx-auto mb-3 text-gray-200" />
              <p className="text-sm">请先创建或选择一个知识库</p>
            </div>
          ) : (
            <>
              {/* KB info */}
              <div>
                <h2 className="text-lg font-semibold text-gray-800">{selectedKb.name}</h2>
                {selectedKb.description && (
                  <p className="text-sm text-gray-500 mt-0.5">{selectedKb.description}</p>
                )}
                <p className="text-xs text-gray-400 mt-1">
                  ID: <span className="font-mono">{selectedKb.id}</span>
                </p>
              </div>

              {/* Tabs */}
              <div className="flex border-b border-gray-200 gap-4">
                {(['documents', 'search'] as const).map((tab) => (
                  <button
                    key={tab}
                    className={cn(
                      'pb-2 text-sm font-medium border-b-2 -mb-px transition-colors',
                      activeTab === tab
                        ? 'border-primary-500 text-primary-600'
                        : 'border-transparent text-gray-500 hover:text-gray-700',
                    )}
                    onClick={() => setActiveTab(tab)}
                  >
                    {tab === 'documents' ? '文档管理' : '语义搜索'}
                  </button>
                ))}
              </div>

              {activeTab === 'documents' ? (
                <div className="space-y-4">
                  <DropZone kbId={selectedKb.id} onSuccess={onDocAdded} />
                  <DocumentList documents={selectedKb.documents} onDelete={deleteDoc} />
                </div>
              ) : (
                <SearchPanel kbIds={[selectedKb.id]} />
              )}
            </>
          )}
        </main>
      </div>
    </div>
  )
}

