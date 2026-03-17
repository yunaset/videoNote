import React, { FC } from 'react'
import { SlidersHorizontal, Menu, RefreshCw } from 'lucide-react'
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip.tsx'

import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useTaskStore } from '@/store/taskStore'
import toast from 'react-hot-toast'
import { ResizablePanel, ResizablePanelGroup, ResizableHandle } from '@/components/ui/resizable'
import {ScrollArea} from "@/components/ui/scroll-area.tsx";
import logo from '@/assets/icon.svg'

interface IProps {
  NoteForm: React.ReactNode
  Preview: React.ReactNode
  History: React.ReactNode
}

const HomeLayout: FC<IProps> = ({ NoteForm, Preview, History }) => {
  const [, setShowSettings] = useState(false)
  const [isMobile, setIsMobile] = useState(false)
  const [activeTab, setActiveTab] = useState<'form' | 'history' | 'preview'>('form')
  const [isRefreshing, setIsRefreshing] = useState(false)
  const tasks = useTaskStore(state => state.tasks)

  // 检测移动端
  useEffect(() => {
    const checkMobile = () => {
      setIsMobile(window.innerWidth < 768)
    }
    
    checkMobile()
    window.addEventListener('resize', checkMobile)
    return () => window.removeEventListener('resize', checkMobile)
  }, [])

  // 手动刷新任务状态
  const handleRefresh = async () => {
    const pendingTasks = tasks.filter(task => task.status !== 'SUCCESS' && task.status !== 'FAILED')
    
    if (pendingTasks.length === 0) {
      toast.success('暂无正在进行的任务')
      return
    }

    setIsRefreshing(true)
    try {
      // 调用全局轮询函数
      if (window.__pollTasksNow) {
        await window.__pollTasksNow()
        toast.success('任务状态已更新')
      } else {
        toast.error('轮询服务未就绪，请稍后重试')
      }
    } catch (error) {
      console.error('手动刷新失败：', error)
      toast.error('刷新失败，请检查网络连接')
    } finally {
      setIsRefreshing(false)
    }
  }

  // 移动端布局
  if (isMobile) {
    return (
      <div className="flex h-screen flex-col overflow-hidden">
        {/* 移动端头部 */}
        <header className="flex h-16 items-center justify-between px-4 border-b border-neutral-200 bg-white safe-area-top safe-area-left safe-area-right">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-xl">
              <img src={logo} alt="logo" className="h-full w-full object-contain" />
            </div>
            <div className="text-xl font-bold text-gray-800">BiliNote</div>
          </div>
          <div className="flex items-center gap-2">
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <button
                    onClick={handleRefresh}
                    disabled={isRefreshing}
                    className="p-2 mobile-touch rounded-lg hover:bg-gray-100 transition-colors"
                  >
                    <RefreshCw 
                      className={`h-6 w-6 text-muted-foreground hover:text-primary cursor-pointer ${
                        isRefreshing ? 'animate-spin' : ''
                      }`} 
                    />
                  </button>
                </TooltipTrigger>
                <TooltipContent>
                  <p>刷新任务状态</p>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
            <Link to={'/settings'} className="p-2 mobile-touch rounded-lg hover:bg-gray-100 transition-colors">
              <SlidersHorizontal className="h-6 w-6 text-muted-foreground hover:text-primary cursor-pointer" />
            </Link>
          </div>
        </header>

        {/* 移动端标签导航 */}
        <div className="flex border-b border-neutral-200 bg-white safe-area-left safe-area-right">
          <button
            className={`flex-1 py-4 px-2 text-base font-medium transition-colors mobile-touch ${
              activeTab === 'form'
                ? 'text-primary border-b-2 border-primary bg-primary/5'
                : 'text-gray-600 hover:text-gray-900 active:bg-gray-50'
            }`}
            onClick={() => setActiveTab('form')}
          >
            生成笔记
          </button>
          <button
            className={`flex-1 py-4 px-2 text-base font-medium transition-colors mobile-touch ${
              activeTab === 'history'
                ? 'text-primary border-b-2 border-primary bg-primary/5'
                : 'text-gray-600 hover:text-gray-900 active:bg-gray-50'
            }`}
            onClick={() => setActiveTab('history')}
          >
            历史记录
          </button>
          <button
            className={`flex-1 py-4 px-2 text-base font-medium transition-colors mobile-touch ${
              activeTab === 'preview'
                ? 'text-primary border-b-2 border-primary bg-primary/5'
                : 'text-gray-600 hover:text-gray-900 active:bg-gray-50'
            }`}
            onClick={() => setActiveTab('preview')}
          >
            笔记预览
          </button>
        </div>

        {/* 移动端内容区域 */}
        <div className="flex-1 overflow-hidden bg-white safe-area-bottom">
          {activeTab === 'form' && (
            <ScrollArea className="h-full">
              <div className="px-4 py-6 pb-8">{NoteForm}</div>
            </ScrollArea>
          )}
          {activeTab === 'history' && (
            <ScrollArea className="h-full">
              <div className="h-full">{History}</div>
            </ScrollArea>
          )}
          {activeTab === 'preview' && (
            <div className="h-full">{Preview}</div>
          )}
        </div>
      </div>
    )
  }

  // 桌面端布局（原有代码）
  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <ResizablePanelGroup direction="horizontal" className="h-full w-full">
        {/* 左边表单 */}
        <ResizablePanel defaultSize={23} minSize={10} maxSize={35}>
          <aside className="flex h-full flex-col overflow-hidden border-r border-neutral-200 bg-white">
            <header className="flex h-16 items-center justify-between px-6">
              <div className="flex items-center gap-2">
                <div className="flex h-10 w-10 items-center justify-center overflow-hidden rounded-2xl">
                  <img src={logo} alt="logo" className="h-full w-full object-contain" />
                </div>
                <div className="text-2xl font-bold text-gray-800">BiliNote</div>
              </div>
              <div>
                <TooltipProvider>
                  <Tooltip>
                    <TooltipTrigger onClick={() => setShowSettings(true)}>
                      <Link to={'/settings'}>
                        <SlidersHorizontal className="text-muted-foreground hover:text-primary cursor-pointer" />
                      </Link>
                    </TooltipTrigger>
                    <TooltipContent>
                      <span>全局配置</span>
                    </TooltipContent>
                  </Tooltip>
                </TooltipProvider>
              </div>
            </header>
            <ScrollArea className="flex-1 overflow-auto">
              <div className='p-4'>{NoteForm}</div>
            </ScrollArea>
          </aside>
        </ResizablePanel>

        <ResizableHandle className="hidden md:flex" />

        {/* 中间历史 */}
        <ResizablePanel defaultSize={16} minSize={10} maxSize={30} className="hidden md:block">
          <aside className="flex h-full flex-col overflow-hidden border-r border-neutral-200 bg-white">
            <ScrollArea className="flex-1 overflow-auto">
            <div className="">{History}</div>
            </ScrollArea>
          </aside>
        </ResizablePanel>

        <ResizableHandle className="hidden md:flex" />

        {/* 右边预览 */}
        <ResizablePanel defaultSize={61} minSize={30} className="hidden md:block">
          <main className="flex h-full flex-col overflow-hidden bg-white p-6">{Preview}</main>
        </ResizablePanel>
      </ResizablePanelGroup>
    </div>
  )
}

export default HomeLayout
