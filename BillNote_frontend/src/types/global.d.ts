declare global {
  interface Window {
    __pollTasksNow?: () => Promise<void>
    __isTaskPolling?: () => boolean
    __debugTasks?: () => void
  }
}

export {}