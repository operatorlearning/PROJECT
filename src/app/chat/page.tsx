import { useState, useRef, useEffect, useCallback } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Send, Plus, Trash2, MessageSquare, Bot, Copy, Check, ChevronDown, ChevronRight, Sparkles, Cpu, Code2, Languages, Wrench, Cloud, Clock, Calculator, Search } from 'lucide-react'
import { chatApi } from '@/services/api'
import { cn } from '@/utils/cn'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import toast from 'react-hot-toast'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

interface Conversation {
  id: string
  title: string
  updated_at: string
  messages: Message[]
}

function parseThinkBlocks(content: string): { think: string; answer: string } {
  const thinkMatch = content.match(/^<think>([\s\S]*?)<\/think>\s*/i)
  if (thinkMatch) {
    return { think: thinkMatch[1].trim(), answer: content.slice(thinkMatch[0].length).trim() }
  }
  return { think: '', answer: content }
}

interface ToolCallEntry {
  index: number
  status: string
  toolName: string
  args: string
  result: string
}

function parseToolCalls(content: string): { toolCalls: ToolCallEntry[]; answer: string } {
  const toolMatch = content.match(/<tool_calls>([\s\S]*?)<\/tool_calls>\s*/i)
  if (!toolMatch) return { toolCalls: [], answer: content }

  const toolSection = toolMatch[1].trim()
  const answer = content.slice(toolMatch.index! + toolMatch[0].length).trim()
  const entries: ToolCallEntry[] = []

  const lines = toolSection.split('\n')
  let i = 0
  while (i < lines.length) {
    const headerMatch = lines[i].match(/^\[(\d+)\]\s*(✅|❌)\s*\*\*(.+?)\*\*\((.+)\)/)
    if (headerMatch) {
      const entry: ToolCallEntry = {
        index: parseInt(headerMatch[1]),
        status: headerMatch[2],
        toolName: headerMatch[3],
        args: headerMatch[4],
        result: '',
      }
      // next line is the result (starts with →)
      if (i + 1 < lines.length && lines[i + 1].trim().startsWith('→')) {
        entry.result = lines[i + 1].trim().slice(1).trim()
        i += 2
      } else {
        i += 1
      }
      entries.push(entry)
    } else {
      i += 1
    }
  }
  return { toolCalls: entries, answer }
}

const TOOL_ICONS: Record<string, typeof Wrench> = {
  get_weather: Cloud,
  get_current_time: Clock,
  calculator: Calculator,
  web_search: Search,
}

function ToolCallsBlock({ calls }: { calls: ToolCallEntry[] }) {
  const [open, setOpen] = useState(true)
  return (
    <div className="mb-3 rounded-xl border border-indigo-100 bg-gradient-to-br from-indigo-50/80 to-purple-50/40 overflow-hidden">
      <button
        className="w-full flex items-center gap-2 px-3 py-2 text-left hover:bg-indigo-50/60 transition-colors"
        onClick={() => setOpen(!open)}
      >
        <Wrench className="w-3.5 h-3.5 text-indigo-500" />
        <span className="text-xs font-medium text-indigo-700">工具调用</span>
        <span className="text-[10px] text-indigo-400 ml-1">({calls.length} 次)</span>
        <span className="ml-auto">
          {open ? <ChevronDown className="w-3.5 h-3.5 text-indigo-400" /> : <ChevronRight className="w-3.5 h-3.5 text-indigo-400" />}
        </span>
      </button>
      {open && (
        <div className="px-3 pb-3 space-y-2">
          {calls.map((tc) => {
            const Icon = TOOL_ICONS[tc.toolName] || Wrench
            return (
              <div key={tc.index} className="rounded-lg bg-white/80 border border-indigo-100/60 p-2.5 shadow-sm">
                <div className="flex items-start gap-2">
                  <div className="w-6 h-6 rounded-md bg-indigo-100 flex items-center justify-center shrink-0 mt-0.5">
                    <Icon className="w-3.5 h-3.5 text-indigo-600" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-1.5">
                      <span className="text-xs font-semibold text-gray-700">{tc.toolName}</span>
                      <span className="text-[10px]">{tc.status}</span>
                    </div>
                    <div className="mt-1 text-[11px] text-gray-500 font-mono bg-gray-50 rounded px-2 py-1 break-all">
                      {tc.args}
                    </div>
                    {tc.result && (
                      <div className="mt-1.5 text-[11px] text-gray-600 bg-green-50 border border-green-100 rounded px-2 py-1.5 break-all max-h-32 overflow-y-auto">
                        <span className="text-green-600 font-medium">返回: </span>
                        {tc.result}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false)
  const handleCopy = () => {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }
  return (
    <button onClick={handleCopy} className="opacity-0 group-hover:opacity-100 p-1.5 rounded-lg text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-all" title="复制">
      {copied ? <Check className="w-3.5 h-3.5 text-green-500" /> : <Copy className="w-3.5 h-3.5" />}
    </button>
  )
}

function ThinkBlock({ content }: { content: string }) {
  const [open, setOpen] = useState(false)
  const lines = content.split('\n').length
  return (
    <div className="think-block mb-3">
      <button className="think-block-header w-full text-left" onClick={() => setOpen(!open)}>
        {open ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
        <span>思考过程</span>
        <span className="ml-auto text-amber-500/60">{lines} 行</span>
      </button>
      {open && (
        <div className="think-block-content">
          <pre className="whitespace-pre-wrap font-mono">{content}</pre>
        </div>
      )}
    </div>
  )
}

function AssistantContent({ content }: { content: string }) {
  const { toolCalls, answer: contentAfterTools } = parseToolCalls(content)
  const { think, answer } = parseThinkBlocks(contentAfterTools)
  return (
    <div>
      {toolCalls.length > 0 && <ToolCallsBlock calls={toolCalls} />}
      {think && <ThinkBlock content={think} />}
      <div className="markdown-body">
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{answer || contentAfterTools}</ReactMarkdown>
      </div>
    </div>
  )
}

function formatTime(iso: string) {
  const d = new Date(iso)
  const now = new Date()
  const diffDays = Math.floor((now.getTime() - d.getTime()) / 86400000)
  if (diffDays === 0) return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  if (diffDays === 1) return '昨天'
  if (diffDays < 7) return `${diffDays} 天前`
  return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
}

const SUGGESTIONS = [
  { icon: Cloud, text: '北京今天天气怎么样？' },
  { icon: Clock, text: '现在几点了？纽约呢？' },
  { icon: Calculator, text: '帮我算一下 sin(pi/4) + cos(pi/3)' },
  { icon: Sparkles, text: '上海的天气和温度，并帮我把温度转换成华氏度' },
]

export default function ChatPage() {
  const { conversationId } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [input, setInput] = useState('')
  const [localMessages, setLocalMessages] = useState<Message[]>([])
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const { data: conversations = [] } = useQuery<Conversation[]>({
    queryKey: ['conversations'],
    queryFn: () => chatApi.listConversations().then((r: any) => r.data),
  })

  const { data: currentConv } = useQuery<Conversation>({
    queryKey: ['conversation', conversationId],
    queryFn: () => chatApi.getConversation(conversationId!).then((r: any) => r.data),
    enabled: !!conversationId,
  })

  useEffect(() => {
    setLocalMessages(currentConv?.messages || [])
  }, [currentConv])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [localMessages])

  useEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 200) + 'px'
  }, [input])

  const sendMutation = useMutation({
    mutationFn: (msg: string) =>
      chatApi.sendMessage({ message: msg, conversation_id: conversationId }),
    onMutate: (msg) => {
      setLocalMessages((prev) => [
        ...prev,
        { id: Date.now().toString(), role: 'user', content: msg, created_at: new Date().toISOString() },
      ])
      setInput('')
    },
    onSuccess: (res: any) => {
      const data = res.data
      setLocalMessages((prev) => [...prev, { ...data.message, role: 'assistant' }])
      if (!conversationId) navigate(`/chat/${data.conversation_id}`)
      queryClient.invalidateQueries({ queryKey: ['conversations'] })
    },
    onError: () => {
      toast.error('发送失败，请重试')
      setLocalMessages((prev) => prev.slice(0, -1))
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => chatApi.deleteConversation(id),
    onSuccess: (_: any, id: string) => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] })
      if (conversationId === id) navigate('/chat')
      toast.success('已删除')
    },
  })

  const handleSend = useCallback((text?: string) => {
    const msg = (text ?? input).trim()
    if (!msg || sendMutation.isPending) return
    sendMutation.mutate(msg)
  }, [input, sendMutation])

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <div className="flex h-full">
      {/* 对话列表 */}
      <div className="w-60 border-r border-gray-100 bg-white flex flex-col shrink-0">
        <div className="p-3 border-b border-gray-50">
          <button onClick={() => navigate('/chat')} className="btn-primary w-full flex items-center gap-2 justify-center text-sm py-2">
            <Plus className="w-4 h-4" />
            新对话
          </button>
        </div>
        <div className="flex-1 overflow-y-auto py-2 px-2">
          {conversations.length === 0 ? (
            <p className="text-center text-gray-300 text-xs mt-10">暂无对话</p>
          ) : (
            conversations.map((conv: Conversation) => (
              <div
                key={conv.id}
                onClick={() => navigate(`/chat/${conv.id}`)}
                className={cn(
                  'group flex items-start gap-2 px-2.5 py-2 rounded-lg cursor-pointer transition-colors mb-0.5',
                  conv.id === conversationId ? 'bg-primary-50 text-primary-700' : 'hover:bg-gray-50 text-gray-700',
                )}
              >
                <MessageSquare className={cn('w-3.5 h-3.5 mt-0.5 shrink-0', conv.id === conversationId ? 'text-primary-400' : 'text-gray-300')} />
                <div className="flex-1 min-w-0">
                  <p className="text-xs truncate font-medium leading-snug">{conv.title}</p>
                  <p className="text-[10px] text-gray-400 mt-0.5">{formatTime(conv.updated_at)}</p>
                </div>
                <button
                  className="opacity-0 group-hover:opacity-100 p-0.5 hover:text-red-400 shrink-0 mt-0.5"
                  onClick={(e) => { e.stopPropagation(); deleteMutation.mutate(conv.id) }}
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      {/* 聊天主区域 */}
      <div className="flex-1 flex flex-col min-w-0 bg-gray-50/50">
        {/* 顶栏 */}
        <div className="h-12 border-b border-gray-100 bg-white px-5 flex items-center gap-3 shrink-0">
          <Bot className="w-4 h-4 text-primary-500" />
          <span className="text-sm font-medium text-gray-700">
            {currentConv?.title ?? 'AgentFlow 助手'}
          </span>
          <span className="ml-auto text-xs text-gray-400 bg-gradient-to-r from-gray-50 to-blue-50 px-2.5 py-0.5 rounded-full border border-gray-100">
            Qwen Plus
          </span>
        </div>

        {/* 消息区 */}
        <div className="flex-1 overflow-y-auto px-4 py-6">
          {localMessages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center">
              <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-primary-100 to-primary-200 flex items-center justify-center mb-4">
                <Bot className="w-7 h-7 text-primary-600" />
              </div>
              <h2 className="text-lg font-semibold text-gray-700 mb-1">AgentFlow 助手</h2>
              <p className="text-sm text-gray-400 mb-8">由 Qwen Plus 驱动，有什么可以帮你的？</p>
              <div className="grid grid-cols-2 gap-2 w-full max-w-xl">
                {SUGGESTIONS.map(({ icon: Icon, text }) => (
                  <button
                    key={text}
                    onClick={() => handleSend(text)}
                    className="flex items-start gap-2.5 p-3 bg-white rounded-xl border border-gray-100 hover:border-primary-200 hover:bg-primary-50/50 text-left transition-all group shadow-sm"
                  >
                    <Icon className="w-4 h-4 text-primary-400 mt-0.5 shrink-0" />
                    <span className="text-xs text-gray-600 group-hover:text-gray-800 leading-relaxed">{text}</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="max-w-3xl mx-auto space-y-5">
              {localMessages.map((msg) => (
                <div key={msg.id} className={cn('flex gap-3 group', msg.role === 'user' && 'flex-row-reverse')}>
                  {/* 头像 */}
                  <div className={cn(
                    'w-7 h-7 rounded-lg flex items-center justify-center text-xs shrink-0 mt-0.5',
                    msg.role === 'user' ? 'bg-primary-500 text-white font-semibold' : 'bg-white border border-gray-100 shadow-sm text-base',
                  )}>
                    {msg.role === 'user' ? 'U' : '🤖'}
                  </div>

                  {/* 消息内容 */}
                  <div className={cn('relative max-w-[80%]', msg.role === 'user' ? 'items-end' : 'items-start')}>
                    <div className={cn(
                      'rounded-2xl px-4 py-3',
                      msg.role === 'user' ? 'bg-primary-500 text-white text-sm rounded-tr-sm' : 'bg-white border border-gray-100 shadow-sm rounded-tl-sm',
                    )}>
                      {msg.role === 'assistant'
                        ? <AssistantContent content={msg.content} />
                        : <p className="whitespace-pre-wrap text-sm leading-relaxed">{msg.content}</p>
                      }
                    </div>
                    <div className={cn('flex items-center gap-1 mt-1 px-1', msg.role === 'user' ? 'justify-end' : 'justify-start')}>
                      <span className="text-[10px] text-gray-300">{formatTime(msg.created_at)}</span>
                      <CopyButton text={msg.content} />
                    </div>
                  </div>
                </div>
              ))}

              {/* 打字动画 */}
              {sendMutation.isPending && (
                <div className="flex gap-3">
                  <div className="w-7 h-7 rounded-lg bg-white border border-gray-100 shadow-sm flex items-center justify-center text-base mt-0.5">
                    🤖
                  </div>
                  <div className="bg-white border border-gray-100 shadow-sm rounded-2xl rounded-tl-sm px-4 py-3">
                    <div className="flex gap-1 items-center h-4">
                      {[0, 1, 2].map((i) => (
                        <span key={i} className="w-1.5 h-1.5 bg-gray-300 rounded-full animate-bounce" style={{ animationDelay: `${i * 0.18}s` }} />
                      ))}
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* 输入框 */}
        <div className="border-t border-gray-100 px-4 py-3 bg-white">
          <div className="max-w-3xl mx-auto">
            <div className="flex gap-2 items-end bg-gray-50 border border-gray-200 rounded-2xl px-4 py-2.5 focus-within:border-primary-300 focus-within:ring-2 focus-within:ring-primary-100 transition-all">
              <textarea
                ref={textareaRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="发消息给 AI 助手...（Enter 发送，Shift+Enter 换行）"
                rows={1}
                className="flex-1 bg-transparent text-sm text-gray-800 placeholder:text-gray-400 focus:outline-none resize-none leading-relaxed py-0.5"
                style={{ minHeight: '24px', maxHeight: '160px' }}
              />
              <button
                onClick={() => handleSend()}
                disabled={!input.trim() || sendMutation.isPending}
                className={cn(
                  'w-8 h-8 rounded-xl flex items-center justify-center transition-all shrink-0',
                  input.trim() && !sendMutation.isPending
                    ? 'bg-primary-600 text-white hover:bg-primary-700 shadow-sm'
                    : 'bg-gray-200 text-gray-400 cursor-not-allowed',
                )}
              >
                <Send className="w-3.5 h-3.5" />
              </button>
            </div>
            <p className="text-center text-[10px] text-gray-300 mt-1.5">AI 可能出错，请独立判断重要信息</p>
          </div>
        </div>
      </div>
    </div>
  )
}
