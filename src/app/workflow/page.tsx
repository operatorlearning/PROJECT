import { useState, useRef, useEffect, useCallback } from 'react'
import {
  Plus, Play, Save, ArrowLeft, Trash2, GitBranch,
  Code2, BookOpen, Flag, Sparkles, X, Loader2,
  CheckCircle2, XCircle, Settings2, Zap, MousePointer,
} from 'lucide-react'
import { cn } from '@/utils/cn'
import { workflowApi, type Workflow, type WorkflowRunResult } from '@/services/api'
import toast from 'react-hot-toast'

/* ================================================================
   Types
   ================================================================ */
interface WNode {
  id: string
  type: string
  position: { x: number; y: number }
  data: Record<string, any>
}
interface WEdge {
  id: string
  source: string
  target: string
  sourceHandle?: string
  targetHandle?: string
}
interface ConnState { nodeId: string; handle: string }

/* ================================================================
   Constants
   ================================================================ */
const NODE_W = 220
const NODE_H = 76
const PORT_R = 7

const NODE_TYPES = [
  { type: 'start',   label: '开始',     icon: Play,      color: '#10b981', bg: '#ecfdf5' },
  { type: 'llm',     label: 'LLM 调用', icon: Sparkles,  color: '#3b82f6', bg: '#eff6ff' },
  { type: 'condition', label: '条件判断', icon: GitBranch, color: '#f59e0b', bg: '#fffbeb' },
  { type: 'knowledge_retrieval', label: '知识检索', icon: BookOpen, color: '#06b6d4', bg: '#ecfeff' },
  { type: 'code',    label: '文本处理', icon: Code2,     color: '#8b5cf6', bg: '#f5f3ff' },
  { type: 'output',  label: '输出',     icon: Flag,      color: '#ef4444', bg: '#fef2f2' },
] as const

const PROVIDERS = [
  { value: 'default', label: '通义千问 (Qwen)' },
]
const MODELS: Record<string, { value: string; label: string }[]> = {
  default: [
    { value: 'qwen-turbo', label: 'Qwen Turbo' },
    { value: 'qwen-plus',  label: 'Qwen Plus' },
    { value: 'qwen-max',   label: 'Qwen Max' },
  ],
}

/* ================================================================
   Helpers
   ================================================================ */
const uid = () => `n_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`

const getTypeMeta = (type: string) =>
  NODE_TYPES.find(t => t.type === type) ?? NODE_TYPES[0]

const defaultData = (type: string): Record<string, any> => {
  const base = { label: getTypeMeta(type).label }
  if (type === 'llm') return { ...base, provider: 'default', model: 'qwen-plus', system_prompt: '', prompt: '{{input}}', temperature: 0.7 }
  if (type === 'condition') return { ...base, condition_type: 'contains', condition_value: '' }
  if (type === 'knowledge_retrieval') return { ...base, kb_ids: [], top_k: 5 }
  if (type === 'code') return { ...base, operation: 'template', template: '{{input}}' }
  return base
}

const bez = (sx: number, sy: number, tx: number, ty: number) => {
  const dx = Math.max(Math.abs(tx - sx) * 0.5, 50)
  return `M ${sx} ${sy} C ${sx + dx} ${sy}, ${tx - dx} ${ty}, ${tx} ${ty}`
}

const outPort = (n: WNode, h = 'output') => {
  if (n.type === 'condition') {
    const off = h === 'true' ? NODE_H * 0.33 : NODE_H * 0.66
    return { x: n.position.x + NODE_W, y: n.position.y + off }
  }
  return { x: n.position.x + NODE_W, y: n.position.y + NODE_H / 2 }
}
const inPort = (n: WNode) => ({ x: n.position.x, y: n.position.y + NODE_H / 2 })

/* ================================================================
   Main Component
   ================================================================ */
export default function WorkflowPage() {
  /* ---- list state ---- */
  const [workflows, setWorkflows] = useState<Workflow[]>([])
  const [loading, setLoading] = useState(true)
  const [showCreate, setShowCreate] = useState(false)
  const [newName, setNewName] = useState('')

  /* ---- editor state ---- */
  const [view, setView] = useState<'list' | 'editor'>('list')
  const [curWf, setCurWf] = useState<Workflow | null>(null)
  const [nodes, setNodes] = useState<WNode[]>([])
  const [edges, setEdges] = useState<WEdge[]>([])
  const [selId, setSelId] = useState<string | null>(null)
  const [conn, setConn] = useState<ConnState | null>(null)
  const [mpos, setMpos] = useState({ x: 0, y: 0 })
  const [saving, setSaving] = useState(false)
  const [showRun, setShowRun] = useState(false)
  const [runInput, setRunInput] = useState('')
  const [running, setRunning] = useState(false)
  const [runResult, setRunResult] = useState<WorkflowRunResult | null>(null)
  const [showResult, setShowResult] = useState(false)

  const containerRef = useRef<HTMLDivElement>(null)

  /* ---- lifecycle ---- */
  useEffect(() => { loadList() }, [])

  const loadList = async () => {
    setLoading(true)
    try { const { data } = await workflowApi.list(); setWorkflows(data) }
    finally { setLoading(false) }
  }

  /* ---- list actions ---- */
  const createWf = async () => {
    if (!newName.trim()) return
    try {
      const { data } = await workflowApi.create({ name: newName.trim() })
      setNewName(''); setShowCreate(false)
      openEditor(data)
    } catch { toast.error('创建失败') }
  }
  const deleteWf = async (id: string) => {
    if (!confirm('确定删除该工作流？')) return
    try { await workflowApi.delete(id); setWorkflows(w => w.filter(x => x.id !== id)); toast.success('已删除') }
    catch { toast.error('删除失败') }
  }
  const openEditor = (wf: Workflow) => {
    setCurWf(wf); setNodes(wf.nodes || []); setEdges(wf.edges || [])
    setSelId(null); setRunResult(null); setShowResult(false); setView('editor')
  }
  const closeEditor = () => { setView('list'); setCurWf(null); loadList() }

  /* ---- editor actions ---- */
  const addNode = (type: string) => {
    const id = uid()
    const cx = 350 + Math.random() * 300
    const cy = 80 + nodes.length * 120
    setNodes(prev => [...prev, { id, type, position: { x: cx, y: cy }, data: defaultData(type) }])
    setSelId(id)
  }
  const delNode = (id: string) => {
    setNodes(p => p.filter(n => n.id !== id))
    setEdges(p => p.filter(e => e.source !== id && e.target !== id))
    if (selId === id) setSelId(null)
  }
  const delEdge = (id: string) => { setEdges(p => p.filter(e => e.id !== id)) }
  const updateNodeData = (id: string, key: string, val: any) => {
    setNodes(p => p.map(n => n.id === id ? { ...n, data: { ...n.data, [key]: val } } : n))
  }

  const saveWf = async () => {
    if (!curWf) return; setSaving(true)
    try { await workflowApi.update(curWf.id, { nodes, edges }); toast.success('已保存') }
    catch { toast.error('保存失败') }
    finally { setSaving(false) }
  }

  const execWf = async () => {
    if (!curWf) return; setRunning(true); setRunResult(null)
    try {
      await workflowApi.update(curWf.id, { nodes, edges })
      const { data } = await workflowApi.run(curWf.id, runInput)
      setRunResult(data); setShowRun(false); setShowResult(true)
      toast.success('执行完成')
    } catch (e: any) { toast.error(e.response?.data?.detail || '执行失败') }
    finally { setRunning(false) }
  }

  /* ---- drag ---- */
  const startDrag = (nodeId: string, e: React.MouseEvent) => {
    e.stopPropagation()
    const node = nodes.find(n => n.id === nodeId)!
    const sx = e.clientX, sy = e.clientY
    const sp = { ...node.position }
    const onMove = (me: MouseEvent) => {
      setNodes(p => p.map(n => n.id === nodeId ? { ...n, position: { x: Math.max(0, sp.x + me.clientX - sx), y: Math.max(0, sp.y + me.clientY - sy) } } : n))
    }
    const onUp = () => { document.removeEventListener('mousemove', onMove); document.removeEventListener('mouseup', onUp) }
    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', onUp)
  }

  /* ---- connection ---- */
  const clickPort = (nodeId: string, side: 'in' | 'out', handle = 'output') => {
    if (side === 'out') { setConn({ nodeId, handle }); return }
    if (conn && conn.nodeId !== nodeId) {
      const exists = edges.some(e => e.source === conn.nodeId && e.target === nodeId && e.sourceHandle === conn.handle)
      if (!exists) {
        setEdges(p => [...p, { id: uid(), source: conn.nodeId, target: nodeId, sourceHandle: conn.handle, targetHandle: 'input' }])
      }
    }
    setConn(null)
  }
  const handleCanvasMove = useCallback((e: React.MouseEvent) => {
    if (!conn) return
    const c = containerRef.current; if (!c) return
    const r = c.getBoundingClientRect()
    setMpos({ x: e.clientX - r.left + c.scrollLeft, y: e.clientY - r.top + c.scrollTop })
  }, [conn])
  const handleCanvasClick = () => { setConn(null); setSelId(null) }

  /* ---- keyboard ---- */
  useEffect(() => {
    if (view !== 'editor') return
    const fn = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { setConn(null); setSelId(null) }
      if ((e.key === 'Delete' || e.key === 'Backspace') && selId && document.activeElement?.tagName === 'BODY') delNode(selId)
    }
    window.addEventListener('keydown', fn)
    return () => window.removeEventListener('keydown', fn)
  }, [view, selId])

  const selNode = nodes.find(n => n.id === selId)

  /* ================================================================
     Render: List View
     ================================================================ */
  if (view === 'list') return (
    <div className="h-full flex flex-col">
      <div className="border-b border-gray-200/80 px-6 py-4 bg-gradient-to-r from-white to-gray-50/80 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900 flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center">
              <GitBranch className="w-4 h-4 text-white" />
            </div>
            工作流
          </h1>
          <p className="text-sm text-gray-500 mt-0.5 ml-10">可视化编排 Agent 工作流，实现复杂自动化任务</p>
        </div>
        <button className="btn-primary flex items-center gap-2 shadow-lg shadow-primary-500/20" onClick={() => setShowCreate(true)}>
          <Plus className="w-4 h-4" /> 新建工作流
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-6">
        {loading ? <div className="text-center text-gray-400 mt-16"><Loader2 className="w-6 h-6 animate-spin mx-auto mb-2" />加载中...</div> : workflows.length === 0 ? (
          <div className="text-center mt-20">
            <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-violet-100 to-purple-100 flex items-center justify-center mx-auto mb-4">
              <GitBranch className="w-9 h-9 text-violet-400" />
            </div>
            <h3 className="text-lg font-semibold text-gray-600 mb-1">还没有工作流</h3>
            <p className="text-sm text-gray-400 mb-5">创建你的第一个 AI 工作流</p>
            <button className="btn-primary" onClick={() => setShowCreate(true)}><Plus className="w-4 h-4 inline mr-1"/>新建工作流</button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 max-w-5xl">
            {workflows.map(wf => (
              <div key={wf.id} className="group card p-5 hover:shadow-lg transition-all duration-200 border border-gray-100 hover:border-violet-200 cursor-pointer" onClick={() => openEditor(wf)}>
                <div className="flex items-start justify-between mb-3">
                  <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center shadow-sm">
                    <GitBranch className="w-5 h-5 text-white" />
                  </div>
                  <button className="opacity-0 group-hover:opacity-100 p-1.5 rounded-lg hover:bg-red-50 text-gray-400 hover:text-red-500 transition-all" onClick={e => { e.stopPropagation(); deleteWf(wf.id) }}>
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
                <h3 className="font-semibold text-gray-900 mb-1">{wf.name}</h3>
                {wf.description && <p className="text-xs text-gray-500 mb-2 line-clamp-2">{wf.description}</p>}
                <div className="flex items-center gap-3 text-xs text-gray-400 mt-auto pt-2 border-t border-gray-50">
                  <span>{(wf.nodes || []).length} 节点</span>
                  <span>·</span>
                  <span className={cn('px-1.5 py-0.5 rounded-full text-[10px] font-medium', wf.status === 'active' ? 'bg-emerald-50 text-emerald-600' : 'bg-gray-100 text-gray-500')}>
                    {wf.status === 'active' ? '已激活' : '草稿'}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
      {/* Create modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/40 backdrop-blur-sm flex items-center justify-center z-50" onClick={() => setShowCreate(false)}>
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-md p-6" onClick={e => e.stopPropagation()}>
            <h3 className="text-lg font-semibold mb-4">新建工作流</h3>
            <input className="input mb-4" placeholder="输入工作流名称" value={newName} onChange={e => setNewName(e.target.value)} onKeyDown={e => e.key === 'Enter' && createWf()} autoFocus />
            <div className="flex gap-3">
              <button className="btn-secondary flex-1" onClick={() => setShowCreate(false)}>取消</button>
              <button className="btn-primary flex-1" onClick={createWf} disabled={!newName.trim()}>创建</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )

  /* ================================================================
     Render: Editor View
     ================================================================ */
  return (
    <div className="h-full flex flex-col bg-gray-50">
      {/* ---- Toolbar ---- */}
      <div className="h-12 bg-white border-b border-gray-200/80 px-4 flex items-center gap-3 shrink-0 z-20">
        <button className="p-1.5 rounded-lg hover:bg-gray-100 text-gray-500" onClick={closeEditor}><ArrowLeft className="w-4 h-4" /></button>
        <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center">
          <GitBranch className="w-3.5 h-3.5 text-white" />
        </div>
        <span className="font-semibold text-gray-800 text-sm">{curWf?.name}</span>
        <div className="flex-1" />
        {conn && <span className="text-xs text-amber-600 bg-amber-50 px-2 py-1 rounded-full animate-pulse">🔗 点击目标节点的输入端口完成连线</span>}
        <button className="btn-secondary text-xs py-1.5 flex items-center gap-1.5" onClick={saveWf} disabled={saving}>
          {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />} 保存
        </button>
        <button className="btn-primary text-xs py-1.5 flex items-center gap-1.5 shadow-sm" onClick={() => setShowRun(true)}>
          <Play className="w-3.5 h-3.5" /> 运行
        </button>
      </div>

      <div className="flex-1 flex overflow-hidden">
        {/* ---- Node Palette ---- */}
        <div className="w-[168px] bg-white border-r border-gray-100 p-3 flex flex-col gap-1.5 shrink-0 overflow-y-auto">
          <p className="text-[10px] text-gray-400 font-semibold uppercase tracking-wider mb-1 px-1">节点</p>
          {NODE_TYPES.map(({ type, label, icon: Icon, color, bg }) => (
            <button key={type} className="flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-left hover:shadow-md transition-all group border border-transparent hover:border-gray-200"
              style={{ backgroundColor: bg }} onClick={() => addNode(type)}>
              <div className="w-7 h-7 rounded-lg flex items-center justify-center" style={{ backgroundColor: color }}>
                <Icon className="w-3.5 h-3.5 text-white" />
              </div>
              <span className="text-xs font-medium text-gray-700">{label}</span>
            </button>
          ))}
          <div className="mt-auto pt-3 border-t border-gray-100">
            <p className="text-[10px] text-gray-400 px-1 leading-relaxed">
              <MousePointer className="w-3 h-3 inline mr-0.5 -mt-0.5" />
              点击添加节点<br/>
              拖拽节点移动<br/>
              点击端口连线<br/>
              Delete 键删除
            </p>
          </div>
        </div>

        {/* ---- Canvas ---- */}
        <div ref={containerRef} className="flex-1 overflow-auto relative" onMouseMove={handleCanvasMove} onClick={handleCanvasClick}>
          <div className="relative workflow-canvas" style={{ width: 3000, height: 2000, minWidth: '100%', minHeight: '100%' }}>
            {/* SVG edges */}
            <svg className="absolute inset-0 pointer-events-none" width={3000} height={2000}>
              <defs>
                <marker id="arrowhead" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto">
                  <polygon points="0 0, 8 3, 0 6" fill="#94a3b8" />
                </marker>
              </defs>
              {edges.map(edge => {
                const sn = nodes.find(n => n.id === edge.source)
                const tn = nodes.find(n => n.id === edge.target)
                if (!sn || !tn) return null
                const sp = outPort(sn, edge.sourceHandle)
                const tp = inPort(tn)
                const nodeResult = runResult?.node_results?.[edge.source]
                const edgeColor = nodeResult?.status === 'completed' ? '#10b981' : nodeResult?.status === 'failed' ? '#ef4444' : '#94a3b8'
                return <g key={edge.id}>
                  <path d={bez(sp.x, sp.y, tp.x, tp.y)} stroke={edgeColor} strokeWidth={2} fill="none" markerEnd="url(#arrowhead)" />
                  <path d={bez(sp.x, sp.y, tp.x, tp.y)} stroke="transparent" strokeWidth={14} fill="none" className="pointer-events-auto cursor-pointer"
                    onClick={e => { e.stopPropagation(); delEdge(edge.id) }} />
                  {edge.sourceHandle && edge.sourceHandle !== 'output' && (
                    <text x={(sp.x + tp.x) / 2} y={(sp.y + tp.y) / 2 - 8} textAnchor="middle" className="fill-gray-400 text-[10px] pointer-events-none">{edge.sourceHandle === 'true' ? '是' : '否'}</text>
                  )}
                </g>
              })}
              {/* preview line */}
              {conn && (() => { const sn = nodes.find(n => n.id === conn.nodeId); if (!sn) return null; const sp = outPort(sn, conn.handle); return <path d={bez(sp.x, sp.y, mpos.x, mpos.y)} stroke="#94a3b8" strokeWidth={2} fill="none" strokeDasharray="6,4" className="pointer-events-none" /> })()}
            </svg>

            {/* Nodes */}
            {nodes.map(node => {
              const meta = getTypeMeta(node.type)
              const Icon = meta.icon
              const nr = runResult?.node_results?.[node.id]
              const isSel = selId === node.id
              return (
                <div key={node.id}
                  className={cn('absolute rounded-xl border-2 bg-white shadow-sm transition-shadow select-none', isSel ? 'shadow-lg border-blue-400 ring-2 ring-blue-100' : 'border-gray-200 hover:shadow-md')}
                  style={{ left: node.position.x, top: node.position.y, width: NODE_W }}
                  onClick={e => { e.stopPropagation(); setSelId(node.id) }}
                  onMouseDown={e => { if ((e.target as HTMLElement).closest('.port-btn')) return; startDrag(node.id, e) }}
                >
                  {/* status glow */}
                  {nr && <div className={cn('absolute inset-0 rounded-xl', nr.status === 'completed' ? 'ring-2 ring-emerald-300/50' : nr.status === 'failed' ? 'ring-2 ring-red-300/50' : '')} />}
                  {/* top color bar */}
                  <div className="h-1 rounded-t-lg" style={{ backgroundColor: meta.color }} />
                  {/* content */}
                  <div className="px-3 py-2.5 flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: meta.bg }}>
                      <Icon className="w-4 h-4" style={{ color: meta.color }} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-semibold text-gray-800 truncate">{node.data.label || meta.label}</p>
                      <p className="text-[10px] text-gray-400 truncate">{
                        node.type === 'llm' ? (node.data.model || 'qwen-plus') :
                        node.type === 'condition' ? `${node.data.condition_type || 'contains'}` :
                        node.type === 'code' ? (node.data.operation || 'template') :
                        meta.label
                      }</p>
                    </div>
                    {nr && (nr.status === 'completed' ? <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" /> : nr.status === 'failed' ? <XCircle className="w-4 h-4 text-red-500 shrink-0" /> : null)}
                  </div>
                  {/* Input port */}
                  {node.type !== 'start' && (
                    <div className="port-btn absolute rounded-full border-2 border-gray-300 bg-white cursor-crosshair hover:border-blue-500 hover:scale-125 transition-all z-10"
                      style={{ width: PORT_R * 2, height: PORT_R * 2, left: -PORT_R, top: NODE_H / 2 - PORT_R }}
                      onClick={e => { e.stopPropagation(); clickPort(node.id, 'in') }} />
                  )}
                  {/* Output port(s) */}
                  {node.type !== 'output' && node.type !== 'condition' && (
                    <div className="port-btn absolute rounded-full border-2 bg-white cursor-crosshair hover:scale-125 transition-all z-10"
                      style={{ width: PORT_R * 2, height: PORT_R * 2, right: -PORT_R, top: NODE_H / 2 - PORT_R, borderColor: conn?.nodeId === node.id ? '#3b82f6' : '#9ca3af' }}
                      onClick={e => { e.stopPropagation(); clickPort(node.id, 'out') }} />
                  )}
                  {node.type === 'condition' && <>
                    <div className="port-btn absolute rounded-full border-2 border-emerald-400 bg-white cursor-crosshair hover:scale-125 transition-all z-10"
                      style={{ width: PORT_R * 2, height: PORT_R * 2, right: -PORT_R, top: NODE_H * 0.33 - PORT_R }}
                      onClick={e => { e.stopPropagation(); clickPort(node.id, 'out', 'true') }} />
                    <span className="absolute text-[9px] text-emerald-500 font-bold" style={{ right: PORT_R + 4, top: NODE_H * 0.33 - 7 }}>是</span>
                    <div className="port-btn absolute rounded-full border-2 border-red-400 bg-white cursor-crosshair hover:scale-125 transition-all z-10"
                      style={{ width: PORT_R * 2, height: PORT_R * 2, right: -PORT_R, top: NODE_H * 0.66 - PORT_R }}
                      onClick={e => { e.stopPropagation(); clickPort(node.id, 'out', 'false') }} />
                    <span className="absolute text-[9px] text-red-500 font-bold" style={{ right: PORT_R + 4, top: NODE_H * 0.66 - 7 }}>否</span>
                  </>}
                </div>
              )
            })}
          </div>
        </div>

        {/* ---- Config Panel ---- */}
        {selNode && (
          <div className="w-[280px] bg-white border-l border-gray-100 flex flex-col shrink-0 overflow-y-auto">
            <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100">
              <div className="flex items-center gap-2">
                <Settings2 className="w-4 h-4 text-gray-400" />
                <span className="text-sm font-semibold text-gray-700">节点配置</span>
              </div>
              <button className="p-1 rounded hover:bg-red-50 text-gray-400 hover:text-red-500" onClick={() => delNode(selNode.id)}>
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
            <div className="p-4 space-y-3 text-sm">
              <div>
                <label className="text-xs font-medium text-gray-500 mb-1 block">标签</label>
                <input className="input text-sm" value={selNode.data.label || ''} onChange={e => updateNodeData(selNode.id, 'label', e.target.value)} />
              </div>
              {/* LLM config */}
              {selNode.type === 'llm' && <>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">供应商</label>
                  <select className="input text-sm" value={selNode.data.provider || 'default'} onChange={e => updateNodeData(selNode.id, 'provider', e.target.value)}>
                    {PROVIDERS.map(p => <option key={p.value} value={p.value}>{p.label}</option>)}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">模型</label>
                  <select className="input text-sm" value={selNode.data.model || 'qwen-plus'} onChange={e => updateNodeData(selNode.id, 'model', e.target.value)}>
                    {(MODELS[selNode.data.provider || 'default'] || MODELS.default).map(m => <option key={m.value} value={m.value}>{m.label}</option>)}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">系统提示词</label>
                  <textarea className="textarea text-xs" rows={2} placeholder="可选" value={selNode.data.system_prompt || ''} onChange={e => updateNodeData(selNode.id, 'system_prompt', e.target.value)} />
                </div>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">用户提示词模板</label>
                  <textarea className="textarea text-xs font-mono" rows={3} placeholder="使用 {{input}} 引用输入" value={selNode.data.prompt || '{{input}}'} onChange={e => updateNodeData(selNode.id, 'prompt', e.target.value)} />
                </div>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">温度 ({selNode.data.temperature ?? 0.7})</label>
                  <input type="range" min={0} max={2} step={0.1} className="w-full" value={selNode.data.temperature ?? 0.7} onChange={e => updateNodeData(selNode.id, 'temperature', parseFloat(e.target.value))} />
                </div>
              </>}
              {/* Condition config */}
              {selNode.type === 'condition' && <>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">条件类型</label>
                  <select className="input text-sm" value={selNode.data.condition_type || 'contains'} onChange={e => updateNodeData(selNode.id, 'condition_type', e.target.value)}>
                    <option value="contains">包含</option>
                    <option value="not_contains">不包含</option>
                    <option value="length_gt">长度大于</option>
                    <option value="equals">等于</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">条件值</label>
                  <input className="input text-sm" value={selNode.data.condition_value || ''} onChange={e => updateNodeData(selNode.id, 'condition_value', e.target.value)} />
                </div>
              </>}
              {/* Code config */}
              {selNode.type === 'code' && <>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">操作</label>
                  <select className="input text-sm" value={selNode.data.operation || 'template'} onChange={e => updateNodeData(selNode.id, 'operation', e.target.value)}>
                    <option value="template">模板替换</option>
                    <option value="uppercase">转大写</option>
                    <option value="lowercase">转小写</option>
                    <option value="word_count">统计字数</option>
                    <option value="extract_first_line">提取首行</option>
                  </select>
                </div>
                {selNode.data.operation === 'template' && (
                  <div>
                    <label className="text-xs font-medium text-gray-500 mb-1 block">模板</label>
                    <textarea className="textarea text-xs font-mono" rows={3} placeholder="使用 {{input}} 引用输入" value={selNode.data.template || '{{input}}'} onChange={e => updateNodeData(selNode.id, 'template', e.target.value)} />
                  </div>
                )}
              </>}
              {/* Node result preview */}
              {runResult?.node_results?.[selNode.id] && (
                <div className="mt-2 pt-3 border-t border-gray-100">
                  <label className="text-xs font-medium text-gray-500 mb-1 block">执行结果</label>
                  <div className={cn('p-2 rounded-lg text-xs max-h-40 overflow-y-auto', runResult.node_results[selNode.id].status === 'completed' ? 'bg-emerald-50 text-emerald-800' : 'bg-red-50 text-red-800')}>
                    <pre className="whitespace-pre-wrap font-mono">{runResult.node_results[selNode.id].output || runResult.node_results[selNode.id].error || '(空)'}</pre>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* ---- Result Panel ---- */}
      {showResult && runResult && (
        <div className="border-t border-gray-200 bg-white shrink-0">
          <div className="flex items-center justify-between px-4 py-2 border-b border-gray-100">
            <div className="flex items-center gap-2">
              {runResult.status === 'completed' ? <CheckCircle2 className="w-4 h-4 text-emerald-500" /> : <XCircle className="w-4 h-4 text-red-500" />}
              <span className="text-sm font-semibold text-gray-700">执行结果</span>
              <span className="text-xs text-gray-400">{runResult.status === 'completed' ? '成功' : '失败'}</span>
            </div>
            <button className="p-1 rounded hover:bg-gray-100" onClick={() => setShowResult(false)}><X className="w-4 h-4 text-gray-400" /></button>
          </div>
          <div className="px-4 py-3 max-h-48 overflow-y-auto">
            {runResult.error ? (
              <p className="text-sm text-red-600">{runResult.error}</p>
            ) : (
              <div className="space-y-2">
                <p className="text-xs font-medium text-gray-500">最终输出：</p>
                <div className="p-3 bg-gray-50 rounded-xl text-sm text-gray-800 whitespace-pre-wrap font-mono">{runResult.output_data?.output || '(空)'}</div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ---- Run Modal ---- */}
      {showRun && (
        <div className="fixed inset-0 bg-black/40 backdrop-blur-sm flex items-center justify-center z-50" onClick={() => !running && setShowRun(false)}>
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg p-6" onClick={e => e.stopPropagation()}>
            <h3 className="text-lg font-semibold mb-1">运行工作流</h3>
            <p className="text-sm text-gray-500 mb-4">输入初始数据，工作流将从【开始】节点执行</p>
            <textarea className="textarea text-sm" rows={5} placeholder="输入工作流的初始文本..." value={runInput} onChange={e => setRunInput(e.target.value)} />
            <div className="flex gap-3 mt-4">
              <button className="btn-secondary flex-1" onClick={() => setShowRun(false)} disabled={running}>取消</button>
              <button className="btn-primary flex-1 flex items-center justify-center gap-2" onClick={execWf} disabled={running}>
                {running ? <><Loader2 className="w-4 h-4 animate-spin" />执行中...</> : <><Play className="w-4 h-4" />运行</>}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
