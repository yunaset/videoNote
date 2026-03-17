import { useState, useEffect } from 'react'
import { useTaskStore } from '@/store/taskStore'

export const useTaskTimer = () => {
  const [currentTime, setCurrentTime] = useState<number>(0)
  const getCurrentTask = useTaskStore(state => state.getCurrentTask)

  useEffect(() => {
    const timer = setInterval(() => {
      const currentTask = getCurrentTask()
      if (currentTask && currentTask.status !== 'SUCCESS' && currentTask.status !== 'FAILED') {
        const startTime = new Date(currentTask.createdAt).getTime()
        const elapsed = Math.floor((Date.now() - startTime) / 1000)
        setCurrentTime(elapsed)
      } else {
        setCurrentTime(0)
      }
    }, 1000)

    return () => clearInterval(timer)
  }, [getCurrentTask])

  const formatTime = (seconds: number) => {
    if (seconds < 60) return `${seconds}秒`
    const minutes = Math.floor(seconds / 60)
    const remainingSeconds = seconds % 60
    return `${minutes}分${remainingSeconds}秒`
  }

  return {
    currentTime,
    formattedTime: formatTime(currentTime)
  }
}