import { FC, useEffect, useState } from 'react'
import HomeLayout from '@/layouts/HomeLayout.tsx'
import NoteForm from '@/pages/HomePage/components/NoteForm.tsx'
import MarkdownViewer from '@/pages/HomePage/components/MarkdownViewer.tsx'
import { useTaskStore } from '@/store/taskStore'
import History from '@/pages/HomePage/components/History.tsx'
type ViewStatus = 'idle' | 'loading' | 'success' | 'failed'
export const HomePage: FC = () => {
  const tasks = useTaskStore(state => state.tasks)
  const currentTaskId = useTaskStore(state => state.currentTaskId)
  const setCurrentTask = useTaskStore(state => state.setCurrentTask)
  const isCreatingNew = useTaskStore(state => state.isCreatingNew)
  const lastNewCreatedAt = useTaskStore(state => state.lastNewCreatedAt)

  const currentTask = tasks.find(t => t.id === currentTaskId)

  const [status, setStatus] = useState<ViewStatus>('idle')

  const content = currentTask?.markdown || ''

  // 自动选择任务逻辑
  useEffect(() => {
    console.log('📋 任务状态检查:', {
      tasksCount: tasks.length,
      currentTaskId,
      hasCurrentTask: !!currentTask,
      isCreatingNew,
      lastNewCreatedAt,
      timeSinceNew: Date.now() - lastNewCreatedAt
    })
    
    // 如果用户正在创建新笔记，不执行自动选择逻辑
    if (isCreatingNew) {
      return
    }
    
    // 如果刚刚点击了新建笔记（3秒内），也不执行自动选择逻辑
    const timeSinceNewCreated = Date.now() - lastNewCreatedAt
    if (lastNewCreatedAt > 0 && timeSinceNewCreated < 3000) {
      console.log('⏳ 刚刚创建新笔记，等待用户操作...')
      return
    }
    
    // 如果没有当前任务但有任务列表，自动选择最新的任务
    // 但是只有在页面初始加载或者任务列表发生变化时才自动选择
    if (!currentTaskId && tasks.length > 0) {
      // 优先选择正在进行中的任务，其次选择最新的已完成任务
      const runningTask = tasks.find(task => 
        task.status !== 'SUCCESS' && task.status !== 'FAILED'
      )
      const latestTask = tasks[0] // tasks数组按创建时间排序，第一个是最新的
      
      const taskToSelect = runningTask || latestTask
      if (taskToSelect) {
        console.log('🎯 自动选择任务:', {
          id: taskToSelect.id, 
          title: taskToSelect.audioMeta.title,
          status: taskToSelect.status,
          isRunning: !!runningTask
        })
        setCurrentTask(taskToSelect.id)
      }
    }
  }, [tasks.length, currentTaskId, setCurrentTask, isCreatingNew, lastNewCreatedAt]) // 添加 lastNewCreatedAt 依赖

  useEffect(() => {
    if (!currentTask) {
      setStatus('idle')
    } else if (['PENDING', 'PARSING', 'DOWNLOADING', 'TRANSCRIBING', 'SUMMARIZING', 'RUNNING'].includes(currentTask.status)) {
      setStatus('loading')
    } else if (currentTask.status === 'SUCCESS') {
      setStatus('success')
    } else if (currentTask.status === 'FAILED') {
      setStatus('failed')
    } else {
      // 默认处理未知状态
      setStatus('idle')
    }
  }, [currentTask])

  // useEffect( () => {
  //     get_task_status('d4e87938-c066-48a0-bbd5-9bec40d53354').then(res=>{
  //         console.log('res1',res)
  //         setContent(res.data.result.markdown)
  //     })
  // }, [tasks]);
  return (
    <HomeLayout
      NoteForm={<NoteForm />}
      Preview={<MarkdownViewer status={status} />}
      History={<History />}
    />
  )
}
