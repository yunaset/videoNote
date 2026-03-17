import { useTaskStore } from '@/store/taskStore'
import { ScrollArea } from '@/components/ui/scroll-area.tsx'
import { Badge } from '@/components/ui/badge.tsx'
import { cn } from '@/lib/utils.ts'
import { Trash } from 'lucide-react'
import { Button } from '@/components/ui/button.tsx'
import PinyinMatch from 'pinyin-match'
import Fuse from 'fuse.js'

import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip.tsx'
import LazyImage from "@/components/LazyImage.tsx";
import {FC, useState ,useEffect } from 'react'

interface NoteHistoryProps {
  onSelect: (taskId: string) => void
  selectedId: string | null
}

const NoteHistory: FC<NoteHistoryProps> = ({ onSelect, selectedId }) => {
  const tasks = useTaskStore(state => state.tasks)
  const removeTask = useTaskStore(state => state.removeTask)
  const baseURL = import.meta.env.VITE_API_BASE_URL || 'api/'
  const [rawSearch, setRawSearch] = useState('')
  const [search, setSearch] = useState('')
  const fuse = new Fuse(tasks, {
    keys: ['audioMeta.title'],
    threshold: 0.4 // 匹配精度（越低越严格）
  })
  useEffect(() => {
    const timer = setTimeout(() => {
      if (rawSearch === '') return
      setSearch(rawSearch)
    }, 300) // 300ms 防抖

    return () => clearTimeout(timer)
  }, [rawSearch])
  const filteredTasks = search.trim()
      ? fuse.search(search).map(result => result.item)
      : tasks
  if (filteredTasks.length === 0) {
    return (
        <>
          <div className="mb-4 md:mb-2">
            <input
                type="text"
                placeholder="搜索笔记标题..."
                className="w-full h-14 md:h-auto rounded-lg md:rounded border border-neutral-300 px-4 md:px-3 py-3 md:py-1 text-base md:text-sm outline-none focus:border-primary mobile-touch form-input"
                value={search}
                onChange={e => setSearch(e.target.value)}
            />
          </div>
          <div className="rounded-lg md:rounded-md border border-neutral-200 bg-neutral-50 py-8 md:py-6 text-center">
            <p className="text-base md:text-sm text-neutral-500">暂无记录</p>
          </div>
        </>

    )
  }


  return (
    <>
      <div className="mb-4 md:mb-2">
        <input
            type="text"
            placeholder="搜索笔记标题..."
            className="w-full h-14 md:h-auto rounded-lg md:rounded border border-neutral-300 px-4 md:px-3 py-3 md:py-1 text-base md:text-sm outline-none focus:border-primary mobile-touch form-input"
            value={rawSearch}
            onChange={e => setRawSearch(e.target.value)}
        />
      </div>
      <div className="flex flex-col gap-4 md:gap-2 overflow-hidden">
        {filteredTasks.map(task => (
          <div
            key={task.id}
            onClick={() => onSelect(task.id)}
            className={cn(
              'flex cursor-pointer flex-col rounded-lg md:rounded-md border border-neutral-200 p-4 md:p-3 mobile-touch mobile-list-item card transition-all duration-200',
              selectedId === task.id && 'border-primary bg-primary-light ring-2 ring-primary/20'
            )}
          >
            <div
              className={cn('flex items-center gap-4 md:gap-4')}
            >
              {/* 封面图 */}
              {task.platform === 'local' ? (
                <img
                  src={
                    task.audioMeta.cover_url ? `${task.audioMeta.cover_url}` : '/placeholder.png'
                  }
                  alt="封面"
                  className="h-12 w-14 md:h-10 md:w-12 rounded-md object-cover flex-shrink-0"
                />
              ) : (
                  <LazyImage
                      src={
                        task.audioMeta.cover_url
                            ? baseURL+`/image_proxy?url=${encodeURIComponent(task.audioMeta.cover_url)}`
                            : '/placeholder.png'
                      }
                      alt="封面"
                      className="h-12 w-14 md:h-10 md:w-12 rounded-md object-cover flex-shrink-0"
                  />
              )}

              {/* 标题 + 状态 */}
              <div className="flex w-full items-center justify-between gap-2 min-w-0">
                <TooltipProvider>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <div className="line-clamp-2 flex-1 overflow-hidden text-base md:text-sm text-ellipsis">
                        {task.audioMeta.title || '未命名笔记'}
                      </div>
                    </TooltipTrigger>
                    <TooltipContent>
                      <p>{task.audioMeta.title || '未命名笔记'}</p>
                    </TooltipContent>
                  </Tooltip>
                </TooltipProvider>
              </div>
            </div>
            <div className={'mt-2 flex items-center justify-between text-[10px]'}>
              <div className="shrink-0 flex items-center gap-2">
                {task.status === 'SUCCESS' && (
                  <>
                    <div className={'bg-primary rounded p-0.5 px-2 text-center text-white'}>
                      已完成
                    </div>
                    {task.totalDuration && (
                      <div className={'bg-green-100 text-green-700 rounded p-0.5 px-2 text-center'}>
                        {task.totalDuration < 60 
                          ? `${task.totalDuration}秒` 
                          : `${Math.floor(task.totalDuration / 60)}分${task.totalDuration % 60}秒`
                        }
                      </div>
                    )}
                  </>
                )}
                {task.status !== 'SUCCESS' && task.status !== 'FAILED' ? (
                  <div className="flex flex-col gap-1 min-w-0">
                    <div className={'rounded bg-blue-500 p-0.5 px-2 text-center text-white text-[10px]'}>
                      进行中
                    </div>
                    {/* 小型进度条 */}
                    {task.progress !== undefined && (
                      <div className="w-full">
                        <div className="w-full bg-gray-200 rounded-full h-1">
                          <div 
                            className="bg-blue-500 h-1 rounded-full transition-all duration-300"
                            style={{ width: `${task.progress}%` }}
                          ></div>
                        </div>
                        <div className="text-[8px] text-blue-600 mt-0.5 truncate">
                          {task.progressMessage || `${task.progress}%`}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <></>
                )}
                {task.status === 'FAILED' && (
                  <div className={'rounded bg-red-500 p-0.5 px-2 text-center text-white'}>失败</div>
                )}
              </div>

              <div>
                <TooltipProvider>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Button
                        type="button"
                        size="small"
                        variant="ghost"
                        onClick={e => {
                          e.stopPropagation()
                          removeTask(task.id)
                        }}
                        className="shrink-0"
                      >
                        <Trash className="text-muted-foreground h-4 w-4" />
                      </Button>
                    </TooltipTrigger>
                    <TooltipContent>
                      <p>删除</p>
                    </TooltipContent>
                  </Tooltip>
                </TooltipProvider>
              </div>
              {/*<div className="shrink-0">*/}
              {/*  {task.status === 'SUCCESS' && <Badge variant="default">已完成</Badge>}*/}
              {/*  {task.status !== 'SUCCESS' && task.status === 'FAILED' && (*/}
              {/*    <Badge variant="outline">等待中</Badge>*/}
              {/*  )}*/}
              {/*  {task.status === 'FAILED' && <Badge variant="destructive">失败</Badge>}*/}
              {/*</div>*/}
            </div>
          </div>
        ))}
      </div>
    </>
  )
}

export default NoteHistory
