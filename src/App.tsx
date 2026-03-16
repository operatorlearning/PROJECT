import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Layout from '@/components/ui/Layout'
import ChatPage from '@/app/chat/page'
import AgentsPage from '@/app/agents/page'
import KnowledgePage from '@/app/knowledge/page'
import WorkflowPage from '@/app/workflow/page'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Navigate to="/chat" replace />} />
          <Route path="chat" element={<ChatPage />} />
          <Route path="chat/:conversationId" element={<ChatPage />} />
          <Route path="agents" element={<AgentsPage />} />
          <Route path="knowledge" element={<KnowledgePage />} />
          <Route path="workflow" element={<WorkflowPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
