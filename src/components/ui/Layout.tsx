import { Outlet, NavLink } from 'react-router-dom'
import { MessageSquare, Bot, BookOpen, GitBranch, Zap } from 'lucide-react'
import { cn } from '@/utils/cn'

const navItems = [
  { to: '/chat', icon: MessageSquare, label: '对话' },
  { to: '/agents', icon: Bot, label: 'Agents' },
  { to: '/knowledge', icon: BookOpen, label: '知识库' },
  { to: '/workflow', icon: GitBranch, label: '工作流' },
]

export default function Layout() {
  return (
    <div className="flex h-screen bg-gray-50">
      {/* 侧边栏 */}
      <aside className="w-[68px] bg-[#0f172a] flex flex-col items-center py-3 gap-1 shrink-0">
        {/* Logo */}
        <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-primary-400 to-primary-600 flex items-center justify-center mb-3 shadow-lg shadow-primary-900/30">
          <Zap className="w-5 h-5 text-white" />
        </div>

        <div className="w-8 border-b border-white/10 mb-1" />

        {navItems.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            title={label}
            className={({ isActive }) =>
              cn(
                'relative w-12 h-12 rounded-xl flex flex-col items-center justify-center gap-0.5',
                'text-slate-500 hover:text-white hover:bg-white/8 transition-all duration-200',
                isActive && 'bg-gradient-to-br from-primary-600/25 to-violet-600/15 text-primary-400 hover:from-primary-600/30 hover:to-violet-600/20 shadow-lg shadow-primary-500/10',
              )
            }
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <span className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-6 bg-primary-400 rounded-r-full" />
                )}
                <Icon className="w-[18px] h-[18px]" />
                <span className="text-[9px] font-medium tracking-wide">{label}</span>
              </>
            )}
          </NavLink>
        ))}

        <div className="mt-auto text-[9px] text-slate-600 font-mono tracking-wide">v1.0</div>
      </aside>

      {/* 主内容区 */}
      <main className="flex-1 overflow-hidden min-w-0">
        <Outlet />
      </main>
    </div>
  )
}
