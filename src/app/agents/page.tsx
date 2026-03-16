import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus, Pencil, Trash2, Bot, MessageSquare, BookOpen } from 'lucide-react'
import { agentApi, knowledgeApi, type KnowledgeBase } from '@/services/api'
import toast from 'react-hot-toast'

interface Agent {
  id: string
  name: string
  description: string
  system_prompt: string
  model: string
  temperature: number
  max_tokens: number
  tools: string[]
  kb_ids: string[]
  is_active: boolean
  avatar: string
}

const defaultForm = {
  name: '',
  description: '',
  system_prompt: '你是一个智能助手，请尽力帮助用户解决问题。',
  model: 'qwen-plus',
  temperature: 0.7,
  max_tokens: 2048,
  tools: [] as string[],
  kb_ids: [] as string[],
  avatar: '🤖',
}

export default function AgentsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [editingAgent, setEditingAgent] = useState<Agent | null>(null)
  const [form, setForm] = useState(defaultForm)

  const { data: agents = [], isLoading } = useQuery<Agent[]>({
    queryKey: ['agents'],
    queryFn: () => agentApi.list().then((r: any) => r.data),
  })

  const { data: allKbs = [] } = useQuery<KnowledgeBase[]>({
    queryKey: ['knowledge-bases'],
    queryFn: () => knowledgeApi.listKbs().then((r: any) => r.data),
  })

  const createMutation = useMutation({
    mutationFn: (data: typeof form) => agentApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['agents'] })
      setShowForm(false)
      setForm(defaultForm)
      toast.success('Agent 创建成功')
    },
    onError: () => toast.error('创建失败'),
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<typeof form> }) =>
      agentApi.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['agents'] })
      setShowForm(false)
      setEditingAgent(null)
      setForm(defaultForm)
      toast.success('Agent 更新成功')
    },
    onError: () => toast.error('更新失败'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => agentApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['agents'] })
      toast.success('Agent 已删除')
    },
    onError: () => toast.error('删除失败'),
  })

  const handleSubmit = () => {
    if (!form.name.trim()) return toast.error('请输入 Agent 名称')
    if (editingAgent) {
      updateMutation.mutate({ id: editingAgent.id, data: form })
    } else {
      createMutation.mutate(form)
    }
  }

  const handleEdit = (agent: Agent) => {
    setEditingAgent(agent)
    setForm({
      name: agent.name,
      description: agent.description,
      system_prompt: agent.system_prompt,
      model: agent.model,
      temperature: agent.temperature,
      max_tokens: agent.max_tokens,
      tools: agent.tools,
      kb_ids: agent.kb_ids || [],
      avatar: agent.avatar,
    })
    setShowForm(true)
  }

  return (
    <div className="h-full flex flex-col">
      <div className="border-b border-gray-200 px-6 py-4 bg-white flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-gray-900">Agent 管理</h1>
          <p className="text-sm text-gray-500 mt-0.5">创建和管理你的 AI Agent</p>
        </div>
        <button
          className="btn-primary flex items-center gap-2"
          onClick={() => {
            setEditingAgent(null)
            setForm(defaultForm)
            setShowForm(true)
          }}
        >
          <Plus className="w-4 h-4" />
          创建 Agent
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-6">
        {isLoading ? (
          <div className="text-center text-gray-400 mt-16">加载中...</div>
        ) : agents.length === 0 ? (
          <div className="text-center mt-16">
            <Bot className="w-16 h-16 text-gray-200 mx-auto mb-4" />
            <p className="text-gray-400">还没有 Agent，立即创建第一个吧</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {agents.map((agent) => (
              <div key={agent.id} className="card p-4 hover:shadow-md transition-shadow">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="text-3xl">{agent.avatar}</div>
                    <div>
                      <h3 className="font-semibold text-gray-900">{agent.name}</h3>
                      <p className="text-xs text-gray-500 mt-0.5">{agent.model}</p>
                    </div>
                  </div>
                  <div className="flex gap-1">
                    <button
                      className="btn-ghost p-1.5"
                      onClick={() => handleEdit(agent)}
                    >
                      <Pencil className="w-3.5 h-3.5" />
                    </button>
                    <button
                      className="btn-ghost p-1.5 hover:text-red-500"
                      onClick={() => deleteMutation.mutate(agent.id)}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
                {agent.description && (
                  <p className="text-sm text-gray-600 mt-3 line-clamp-2">{agent.description}</p>
                )}
                <div className="mt-3 flex items-center gap-2 text-xs text-gray-400">
                  <span>温度: {agent.temperature}</span>
                  <span>·</span>
                  <span>最大 Token: {agent.max_tokens}</span>
                  {agent.kb_ids?.length > 0 && (
                    <>
                      <span>·</span>
                      <span className="flex items-center gap-0.5 text-primary-500">
                        <BookOpen className="w-3 h-3" />
                        {agent.kb_ids.length} 知识库
                      </span>
                    </>
                  )}
                </div>
                <div className="mt-3 pt-3 border-t border-gray-100">
                  <button
                    onClick={() => navigate('/chat', { state: { agentId: agent.id } })}
                    className="w-full flex items-center justify-center gap-1.5 text-xs text-primary-600 font-medium py-1.5 rounded-lg hover:bg-primary-50 transition-colors"
                  >
                    <MessageSquare className="w-3.5 h-3.5" />
                    去对话
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 创建/编辑表单弹窗 */}
      {showForm && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <div className="p-6">
              <h2 className="text-lg font-semibold mb-4">
                {editingAgent ? '编辑 Agent' : '创建 Agent'}
              </h2>
              <div className="space-y-4">
                <div className="flex gap-3">
                  <div className="w-20">
                    <label className="text-sm font-medium text-gray-700 block mb-1">头像</label>
                    <input
                      className="input text-center text-2xl"
                      value={form.avatar}
                      onChange={(e) => setForm({ ...form, avatar: e.target.value })}
                    />
                  </div>
                  <div className="flex-1">
                    <label className="text-sm font-medium text-gray-700 block mb-1">
                      名称 <span className="text-red-500">*</span>
                    </label>
                    <input
                      className="input"
                      placeholder="输入 Agent 名称"
                      value={form.name}
                      onChange={(e) => setForm({ ...form, name: e.target.value })}
                    />
                  </div>
                </div>

                <div>
                  <label className="text-sm font-medium text-gray-700 block mb-1">描述</label>
                  <input
                    className="input"
                    placeholder="简短描述这个 Agent 的用途"
                    value={form.description}
                    onChange={(e) => setForm({ ...form, description: e.target.value })}
                  />
                </div>

                <div>
                  <label className="text-sm font-medium text-gray-700 block mb-1">系统提示词</label>
                  <textarea
                    className="textarea"
                    rows={4}
                    placeholder="输入系统提示词..."
                    value={form.system_prompt}
                    onChange={(e) => setForm({ ...form, system_prompt: e.target.value })}
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-sm font-medium text-gray-700 block mb-1">模型</label>
                    <select
                      className="input"
                      value={form.model}
                      onChange={(e) => setForm({ ...form, model: e.target.value })}
                    >
                      <option value="qwen-plus">Qwen Plus</option>
                      <option value="qwen-turbo">Qwen Turbo</option>
                      <option value="qwen-max">Qwen Max</option>
                      <option value="gpt-4o-mini">GPT-4o Mini</option>
                      <option value="gpt-4o">GPT-4o</option>
                      <option value="deepseek-r1:8b">DeepSeek R1 (本地)</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-sm font-medium text-gray-700 block mb-1">
                      温度 ({form.temperature})
                    </label>
                    <input
                      type="range"
                      min="0"
                      max="2"
                      step="0.1"
                      className="w-full mt-2"
                      value={form.temperature}
                      onChange={(e) =>
                        setForm({ ...form, temperature: parseFloat(e.target.value) })
                      }
                    />
                  </div>
                </div>

                {allKbs.length > 0 && (
                  <div>
                    <label className="text-sm font-medium text-gray-700 block mb-1">
                      关联知识库
                    </label>
                    <div className="space-y-1.5 max-h-36 overflow-y-auto border border-gray-200 rounded-lg p-2">
                      {allKbs.map((kb) => (
                        <label key={kb.id} className="flex items-center gap-2 cursor-pointer hover:bg-gray-50 px-2 py-1 rounded">
                          <input
                            type="checkbox"
                            className="rounded"
                            checked={form.kb_ids.includes(kb.id)}
                            onChange={(e) => {
                              const next = e.target.checked
                                ? [...form.kb_ids, kb.id]
                                : form.kb_ids.filter((id) => id !== kb.id)
                              setForm({ ...form, kb_ids: next })
                            }}
                          />
                          <BookOpen className="w-3.5 h-3.5 text-primary-500 flex-shrink-0" />
                          <span className="text-sm text-gray-700 truncate">{kb.name}</span>
                        </label>
                      ))}
                    </div>
                    {form.kb_ids.length > 0 && (
                      <p className="text-xs text-primary-600 mt-1">已选 {form.kb_ids.length} 个知识库</p>
                    )}
                  </div>
                )}
              </div>

              <div className="flex gap-3 mt-6 pt-4 border-t border-gray-100">
                <button
                  className="btn-secondary flex-1"
                  onClick={() => {
                    setShowForm(false)
                    setEditingAgent(null)
                  }}
                >
                  取消
                </button>
                <button
                  className="btn-primary flex-1"
                  onClick={handleSubmit}
                  disabled={createMutation.isPending || updateMutation.isPending}
                >
                  {editingAgent ? '保存' : '创建'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
