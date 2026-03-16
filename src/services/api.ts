import axios from 'axios'

export const api = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
  timeout: 60000,
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const message = error.response?.data?.detail || error.message || '请求失败'
    console.error('API Error:', message)
    return Promise.reject(error)
  },
)

// ---- Types ----

export interface KnowledgeDocument {
  id: string
  kb_id: string
  title: string
  source: string
  chunk_count: number
  created_at: string
}

export interface KnowledgeBase {
  id: string
  name: string
  description: string
  created_at: string
  updated_at: string
  documents: KnowledgeDocument[]
}

export interface SearchResultItem {
  text: string
  score: number
  doc_id: string
  doc_title: string
  source: string
  chunk_index: number
}

export interface SearchResponse {
  results: SearchResultItem[]
  query: string
  total: number
}

// ---- Agent API ----
export const agentApi = {
  list: () => api.get('/agents'),
  get: (id: string) => api.get(`/agents/${id}`),
  create: (data: any) => api.post('/agents', data),
  update: (id: string, data: any) => api.put(`/agents/${id}`, data),
  delete: (id: string) => api.delete(`/agents/${id}`),
}

// ---- Chat API ----
export const chatApi = {
  listConversations: () => api.get('/chat/conversations'),
  getConversation: (id: string) => api.get(`/chat/conversations/${id}`),
  createConversation: (data?: any) => api.post('/chat/conversations', data || {}),
  deleteConversation: (id: string) => api.delete(`/chat/conversations/${id}`),
  sendMessage: (data: {
    message: string
    conversation_id?: string
    agent_id?: string
    kb_ids?: string[]
    stream?: boolean
  }) => api.post('/chat/send', data),
}

// ---- Knowledge API ----
export const knowledgeApi = {
  listKbs: () => api.get<KnowledgeBase[]>('/knowledge'),
  getKb: (id: string) => api.get<KnowledgeBase>(`/knowledge/${id}`),
  createKb: (data: { name: string; description?: string }) =>
    api.post<KnowledgeBase>('/knowledge', data),
  updateKb: (id: string, data: { name?: string; description?: string }) =>
    api.put<KnowledgeBase>(`/knowledge/${id}`, data),
  deleteKb: (id: string) => api.delete(`/knowledge/${id}`),

  uploadDocument: (kbId: string, file: File, title?: string) => {
    const form = new FormData()
    form.append('file', file)
    if (title) form.append('title', title)
    return api.post<KnowledgeDocument>(`/knowledge/${kbId}/documents/upload`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  addTextDocument: (kbId: string, title: string, text: string, source?: string) => {
    const form = new FormData()
    form.append('title', title)
    form.append('text', text)
    if (source) form.append('source', source)
    return api.post<KnowledgeDocument>(`/knowledge/${kbId}/documents/text`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  deleteDocument: (kbId: string, docId: string) =>
    api.delete(`/knowledge/${kbId}/documents/${docId}`),

  search: (params: { query: string; kb_ids?: string[]; top_k?: number }) =>
    api.post<SearchResponse>('/knowledge/search', params),
}

// ---- Workflow Types ----
export interface WorkflowNode {
  id: string
  type: 'start' | 'llm' | 'condition' | 'knowledge_retrieval' | 'code' | 'output'
  position: { x: number; y: number }
  data: Record<string, any>
}

export interface WorkflowEdge {
  id: string
  source: string
  target: string
  sourceHandle?: string
  targetHandle?: string
}

export interface Workflow {
  id: string
  name: string
  description: string
  nodes: WorkflowNode[]
  edges: WorkflowEdge[]
  status: string
  created_at: string
  updated_at: string
}

export interface WorkflowRunResult {
  id: string
  workflow_id: string
  status: string
  input_data: Record<string, any>
  output_data: Record<string, any>
  node_results: Record<string, { output: string; status: string; error?: string }>
  error?: string
  started_at?: string
  completed_at?: string
  created_at: string
}

// ---- Workflow API ----
export const workflowApi = {
  list: () => api.get<Workflow[]>('/workflow'),
  get: (id: string) => api.get<Workflow>(`/workflow/${id}`),
  create: (data: { name: string; description?: string; nodes?: any[]; edges?: any[] }) =>
    api.post<Workflow>('/workflow', data),
  update: (id: string, data: { name?: string; description?: string; nodes?: any[]; edges?: any[]; status?: string }) =>
    api.put<Workflow>(`/workflow/${id}`, data),
  delete: (id: string) => api.delete(`/workflow/${id}`),
  run: (id: string, input_text: string) =>
    api.post<WorkflowRunResult>(`/workflow/${id}/run`, { input_text }),
  listRuns: (id: string) => api.get<WorkflowRunResult[]>(`/workflow/${id}/runs`),
}

