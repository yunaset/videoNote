import NoteHistory from '@/pages/HomePage/components/NoteHistory.tsx'
import { useTaskStore } from '@/store/taskStore'
import { Info, Clock, Loader2, RefreshCw } from 'lucide-react'
import { ScrollArea } from '@/components/ui/scroll-area.tsx'
import { Button } from '@/components/ui/button.tsx'
import { useState } from 'react'
import toast from 'react-hot-toast'
const History = () => {
  const currentTaskId = useTaskStore(state => state.currentTaskId)
  const setCurrentTask = useTaskStore(state => state.setCurrentTask)
  const tasks = useTaskStore(state => state.tasks)
  const [isRefreshing, setIsRefreshing] = useState(false)

  // 获取进行中的任务数量
  const pendingTasksCount = tasks.filter(task => 
    task.status !== 'SUCCESS' && task.status !== 'FAILED'
  ).length

  // 手动刷新函数
  const handleRefresh = async () => {
    if (pendingTasksCount === 0) {
      toast.success('暂无正在进行的任务')
      return
    }

    setIsRefreshing(true)
    try {
      if (window.__pollTasksNow) {
        await window.__pollTasksNow()
        toast.success(`已刷新 ${pendingTasksCount} 个任务状态`)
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
  return (
    <>
      <div className={'flex h-full w-full flex-col gap-4 md:gap-4 px-4 md:px-2.5 py-4 md:py-1.5'}>
        {/*生成历史    */}
        <div className="flex h-[52px] md:h-[40px] items-center justify-between gap-3 md:my-4">
          <div className="flex items-center gap-3">
            <Clock className="h-6 w-6 md:h-4 md:w-4 text-neutral-500" />
            <h2 className="text-xl md:text-base font-medium text-neutral-900">生成历史</h2>
            {pendingTasksCount > 0 && (
              <div className="flex items-center gap-1">
                <Loader2 className="h-4 w-4 animate-spin text-blue-500" />
                <span className="text-sm text-blue-500">{pendingTasksCount}个进行中</span>
              </div>
            )}
          </div>
          {pendingTasksCount > 0 && (
            <Button
              variant="ghost"
              size="sm"
              onClick={handleRefresh}
              disabled={isRefreshing}
              className="h-8 w-8 p-0 md:h-6 md:w-6"
            >
              <RefreshCw 
                className={`h-4 w-4 text-muted-foreground ${
                  isRefreshing ? 'animate-spin' : ''
                }`} 
              />
            </Button>
          )}
        </div>
        <ScrollArea className="w-full flex-1 md:sm:h-[480px] md:h-[720px] lg:h-[92%]">
          <NoteHistory onSelect={setCurrentTask} selectedId={currentTaskId} />
        </ScrollArea>
      </div>
    </>
  )
}

export default History
