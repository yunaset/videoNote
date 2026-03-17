import { useEffect, useRef, useCallback } from 'react'
import { useTaskStore } from '@/store/taskStore'
import { get_task_status } from '@/services/note.ts'
import toast from 'react-hot-toast'

export const useTaskPolling = (interval = 3000) => {
  const tasks = useTaskStore(state => state.tasks)
  const updateTaskContent = useTaskStore(state => state.updateTaskContent)
  const removeTask = useTaskStore(state => state.removeTask)

  const tasksRef = useRef(tasks)
  const intervalRef = useRef<NodeJS.Timeout | null>(null)
  const isPollingRef = useRef(false)
  const lastActiveTime = useRef(Date.now())
  const taskStartTimes = useRef<Map<string, number>>(new Map())
  const shownErrorToasts = useRef<Set<string>>(new Set()) // 记录已显示错误提示的任务
  const lastCleanupTime = useRef(Date.now())

  // 每次 tasks 更新，把最新的 tasks 同步进去
  useEffect(() => {
    tasksRef.current = tasks
    
    // 记录新任务的开始时间
    tasks.forEach(task => {
      if (task.status !== 'SUCCESS' && task.status !== 'FAILED' && !taskStartTimes.current.has(task.id)) {
        taskStartTimes.current.set(task.id, Date.now())
        console.log(`📝 记录任务开始时间: ${task.id}`)
      } else if (task.status === 'SUCCESS' || task.status === 'FAILED') {
        // 清理已完成任务的记录
        taskStartTimes.current.delete(task.id)
        shownErrorToasts.current.delete(task.id)
      }
    })
  }, [tasks])

  // 轮询函数
  const pollTasks = useCallback(async () => {
    if (isPollingRef.current) return
    isPollingRef.current = true

    try {
      const pendingTasks = tasksRef.current.filter(
        task => task.status !== 'SUCCESS' && task.status !== 'FAILED'
      )

      // 定期清理失败任务（每1分钟清理一次）
      const now = Date.now()
      const CLEANUP_INTERVAL = 1 * 60 * 1000 // 1分钟
      if (now - lastCleanupTime.current > CLEANUP_INTERVAL) {
        const failedTasks = tasksRef.current.filter(task => task.status === 'FAILED')
        if (failedTasks.length > 0) {
          console.log(`🧹 定期清理 ${failedTasks.length} 个失败任务`)
          failedTasks.forEach(task => {
            console.log(`🗑️ 清理失败任务: ${task.id}`)
            removeTask(task.id)
          })
        }
        lastCleanupTime.current = now
      }

      if (pendingTasks.length === 0) {
        isPollingRef.current = false
        return
      }

      console.log(`🔄 轮询 ${pendingTasks.length} 个待处理任务`, pendingTasks.map(t => `${t.id}(${t.status})`))

      // 检查任务超时（10分钟超时）
      const TASK_TIMEOUT = 10 * 60 * 1000 // 10分钟
      
      pendingTasks.forEach(task => {
        const startTime = taskStartTimes.current.get(task.id)
        if (startTime && (now - startTime) > TASK_TIMEOUT) {
          console.log(`⏰ 任务超时，自动标记为失败: ${task.id} (运行了 ${Math.round((now - startTime) / 1000)}秒)`)
          updateTaskContent(task.id, { status: 'FAILED' })
          // 只在首次超时时显示错误提示
          if (!shownErrorToasts.current.has(task.id)) {
            toast.error(`任务超时（10分钟）：${task.audioMeta?.title || '未知标题'}`)
            shownErrorToasts.current.add(task.id)
          }
          taskStartTimes.current.delete(task.id)
          return // 跳过已超时任务的状态检查
        }
      })

      // 过滤掉已超时的任务
      const activeTasks = pendingTasks.filter(task => {
        const startTime = taskStartTimes.current.get(task.id)
        return !startTime || (now - startTime) <= TASK_TIMEOUT
      })

      if (activeTasks.length === 0) {
        isPollingRef.current = false
        return
      }

      // 并行处理所有活跃任务，提高效率
      const results = await Promise.allSettled(
        activeTasks.map(async (task) => {
          console.log(`📡 检查任务状态: ${task.id} (当前状态: ${task.status})`)
          const res = await get_task_status(task.id)
          console.log(`📡 任务 ${task.id} 响应:`, res)
          return { task, res }
        })
      )

      results.forEach((result, index) => {
        const task = activeTasks[index]
        if (result.status === 'fulfilled') {
          const { res } = result.value
          const { status } = res

          console.log(`🔍 任务 ${task.id} - 当前状态: ${task.status}, 服务器状态: ${status}`)

          // 检查是否有进度更新（即使状态相同，进度也可能变化）
          const hasStatusChange = status && status !== task.status
          const hasProgressChange = res.progress !== undefined && res.progress !== task.progress
          const hasProgressMessageChange = res.progress_message !== undefined && res.progress_message !== task.progressMessage
          
          if (hasStatusChange || hasProgressChange || hasProgressMessageChange) {
            if (hasStatusChange) {
              console.log(`🔄 状态变化: ${task.status} -> ${status}`)
            }
            if (hasProgressChange || hasProgressMessageChange) {
              console.log(`📊 进度更新: ${task.progress}% -> ${res.progress}%, 消息: "${task.progressMessage}" -> "${res.progress_message}"`)
            }
            
            if (status === 'SUCCESS') {
              const { markdown, transcript, audio_meta } = res.result || {}
              const startTime = taskStartTimes.current.get(task.id)
              const totalDuration = startTime ? Math.round((Date.now() - startTime) / 1000) : 0
              
              console.log(`✅ 任务成功完成: ${task.id}, 总耗时: ${totalDuration}秒`)
              toast.success(`笔记生成成功：${task.audioMeta?.title || '未知标题'} (耗时: ${totalDuration}秒)`)
              
              // 处理步骤时间信息
              const stepTimings = res.step_timings || []
              
              updateTaskContent(task.id, {
                status,
                markdown,
                transcript,
                audioMeta: audio_meta,
                stepTimings,
                totalDuration,
                progress: 100,
                progressMessage: '完成'
              })
              
              // 清理开始时间记录
              taskStartTimes.current.delete(task.id)
            } else if (status === 'FAILED') {
              console.log(`❌ 任务失败: ${task.id}, 原因:`, res.error || '未知错误')
              // 只在首次失败时显示错误提示
              if (!shownErrorToasts.current.has(task.id)) {
                toast.error(`笔记生成失败：${task.audioMeta?.title || '未知标题'}`)
                shownErrorToasts.current.add(task.id)
              }
              updateTaskContent(task.id, { 
                status,
                progress: 0,
                progressMessage: res.message || '失败' 
              })
            } else if (['PARSING', 'DOWNLOADING', 'TRANSCRIBING', 'SUMMARIZING', 'RUNNING'].includes(status)) {
              // 处理中间状态，包含进度信息
              console.log(`⏳ 任务进行中: ${task.id} - ${status}, 进度: ${res.progress}%, 消息: ${res.progress_message}`)
              updateTaskContent(task.id, { 
                status: hasStatusChange ? status : task.status,
                progress: res.progress,
                progressMessage: res.progress_message
              })
            } else {
              // 处理其他未知状态
              console.log(`🔄 更新任务状态: ${task.id} - ${status}`)
              updateTaskContent(task.id, { 
                status,
                progress: res.progress,
                progressMessage: res.progress_message
              })
            }
          } else if (!status) {
            console.warn(`⚠️ 服务器未返回状态信息: ${task.id}`)
          }
        } else {
          console.error('❌ 任务轮询失败：', task.id, result.reason)
          // 网络错误时不立即标记为失败，给重连机会
          const timeSinceLastActive = Date.now() - lastActiveTime.current
          if (timeSinceLastActive > 60000) { // 改为60秒超时，给更多时间
            console.log(`⏰ 任务超时，标记为失败: ${task.id} (${timeSinceLastActive}ms 无响应)`)
            updateTaskContent(task.id, { status: 'FAILED' })
            // 只在首次网络超时时显示错误提示
            if (!shownErrorToasts.current.has(task.id)) {
              toast.error(`任务超时失败：${task.audioMeta?.title || '未知标题'}`)
              shownErrorToasts.current.add(task.id)
            }
          } else {
            console.log(`🔄 网络错误但未超时，继续等待: ${task.id} (${timeSinceLastActive}ms)`)
          }
        }
      })
    } catch (error) {
      console.error('❌ 轮询过程出错：', error)
    } finally {
      isPollingRef.current = false
    }
  }, [updateTaskContent])

  // 页面可见性检测和恢复
  useEffect(() => {
    const handleVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        console.log('📱 页面恢复可见，立即检查任务状态')
        lastActiveTime.current = Date.now()
        // 页面恢复时立即轮询一次
        pollTasks()
      } else {
        console.log('📱 页面切换到后台')
      }
    }

    document.addEventListener('visibilitychange', handleVisibilityChange)
    return () => document.removeEventListener('visibilitychange', handleVisibilityChange)
  }, [pollTasks])

  // Service Worker 消息监听（如果有的话）
  useEffect(() => {
    const handleMessage = (event: MessageEvent) => {
      if (event.data && event.data.type === 'BACKGROUND_SYNC') {
        console.log('🔄 收到后台同步消息，检查任务状态')
        pollTasks()
      }
    }

    navigator.serviceWorker?.addEventListener('message', handleMessage)
    return () => navigator.serviceWorker?.removeEventListener('message', handleMessage)
  }, [pollTasks])

  // 主轮询逻辑
  useEffect(() => {
    const startPolling = () => {
      if (intervalRef.current) clearInterval(intervalRef.current)
      
      // 立即执行一次
      pollTasks()
      
      intervalRef.current = setInterval(() => {
        lastActiveTime.current = Date.now()
        pollTasks()
      }, interval)
    }

    startPolling()

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current)
        intervalRef.current = null
      }
    }
  }, [interval, pollTasks])

  // 页面焦点事件监听
  useEffect(() => {
    const handleFocus = () => {
      console.log('🎯 页面获得焦点，检查任务状态')
      pollTasks()
    }

    const handleOnline = () => {
      console.log('🌐 网络连接恢复，检查任务状态')
      toast.success('网络连接已恢复')
      pollTasks()
    }

    const handleOffline = () => {
      console.log('📵 网络连接断开')
      toast.error('网络连接已断开，任务可能会暂停')
    }

    window.addEventListener('focus', handleFocus)
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)

    return () => {
      window.removeEventListener('focus', handleFocus)
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
    }
  }, [pollTasks])

  // 调试工具：检查任务运行时间
  const debugTaskTimes = useCallback(() => {
    const now = Date.now()
    console.log('📊 任务运行时间统计:')
    taskStartTimes.current.forEach((startTime, taskId) => {
      const runtime = Math.round((now - startTime) / 1000)
      const task = tasks.find(t => t.id === taskId)
      console.log(`  ${taskId}: ${runtime}秒 (状态: ${task?.status || '未知'})`)
    })
  }, [tasks])

  // 返回手动轮询函数，供外部调用
  return {
    pollNow: pollTasks,
    isPolling: () => isPollingRef.current,
    debugTasks: debugTaskTimes
  }
}