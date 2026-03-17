/* NoteForm.tsx ---------------------------------------------------- */
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form.tsx'
import { useEffect,useState } from 'react'
import { useForm, useWatch, FieldErrors } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'

import { Info, Loader2, Plus } from 'lucide-react'
import { message, Alert } from 'antd'
import { toast } from 'react-hot-toast'
import { generateNote } from '@/services/note.ts'
import { uploadFile } from '@/services/upload.ts'
import { useTaskStore } from '@/store/taskStore'
import { useModelStore } from '@/store/modelStore'
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip.tsx'
import { Checkbox } from '@/components/ui/checkbox.tsx'
import { ScrollArea } from '@/components/ui/scroll-area.tsx'
import { Button } from '@/components/ui/button.tsx'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select.tsx'
import { Input } from '@/components/ui/input.tsx'
import { Textarea } from '@/components/ui/textarea.tsx'
import { noteStyles, noteFormats, videoPlatforms } from '@/constant/note.ts'
import { fetchModels } from '@/services/model.ts'
import { useNavigate } from 'react-router-dom'

/* -------------------- 校验 Schema -------------------- */
const formSchema = z
  .object({
    video_url: z.string().optional(),
    platform: z.string().nonempty('请选择平台'),
    quality: z.enum(['fast', 'medium', 'slow']),
    screenshot: z.boolean().optional(),
    link: z.boolean().optional(),
    model_name: z.string().nonempty('请选择模型'),
    format: z.array(z.string()).default([]),
    style: z.string().nonempty('请选择笔记生成风格'),
    extras: z.string().optional(),
    video_understanding: z.boolean().optional(),
    video_interval: z.coerce.number().min(1).max(30).default(4).optional(),
    grid_size: z
      .tuple([z.coerce.number().min(1).max(10), z.coerce.number().min(1).max(10)])
      .default([3, 3])
      .optional(),
  })
  .superRefine(({ video_url, platform }, ctx) => {
    if (platform === 'local') {
      if (!video_url) {
        ctx.addIssue({ code: 'custom', message: '本地视频路径不能为空', path: ['video_url'] })
      }
    }
    else {
      if (!video_url) {
        ctx.addIssue({ code: 'custom', message: '视频链接不能为空', path: ['video_url'] })
      }
      else {
        // 检查是否包含分享文本格式或标准URL
        const hasShareText = video_url.includes('http') && 
          (video_url.includes('小红书') || video_url.includes('抖音') || 
           video_url.includes('快手') || video_url.includes('bilibili') || 
           video_url.includes('B站') || video_url.includes('YouTube') || 
           video_url.includes('App'))
           
        if (!hasShareText) {
          try {
            const url = new URL(video_url)
            if (!['http:', 'https:'].includes(url.protocol))
              throw new Error()
          }
          catch {
            ctx.addIssue({ code: 'custom', message: '请输入正确的视频链接或分享文本', path: ['video_url'] })
          }
        }
      }
    }
  })

export type NoteFormValues = z.infer<typeof formSchema>

/* -------------------- 可复用子组件 -------------------- */
const SectionHeader = ({ title, tip }: { title: string; tip?: string }) => (
  <div className="my-3 flex items-center justify-between">
    <h2 className="block">{title}</h2>
    {tip && (
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <Info className="hover:text-primary h-4 w-4 cursor-pointer text-neutral-400" />
          </TooltipTrigger>
          <TooltipContent className="text-xs">{tip}</TooltipContent>
        </Tooltip>
      </TooltipProvider>
    )}
  </div>
)

const CheckboxGroup = ({
  value = [],
  onChange,
  disabledMap,
}: {
  value?: string[]
  onChange: (v: string[]) => void
  disabledMap: Record<string, boolean>
}) => (
  <div className="flex flex-wrap gap-3 md:gap-1.5">
    {noteFormats.map(({ label, value: v }) => (
      <label key={v} className="flex items-center gap-2 mobile-touch cursor-pointer py-1 px-1 -mx-1 rounded">
        <Checkbox
          checked={value.includes(v)}
          disabled={disabledMap[v]}
          onCheckedChange={checked =>
            onChange(checked ? [...value, v] : value.filter(x => x !== v))
          }
          className="w-5 h-5 md:w-4 md:h-4"
        />
        <span className="text-base md:text-sm select-none">{label}</span>
      </label>
    ))}
  </div>
)

/* -------------------- 主组件 -------------------- */
const NoteForm = () => {
  const navigate = useNavigate();
  const [isUploading, setIsUploading] = useState(false)
  const [uploadSuccess, setUploadSuccess] = useState(false)
  /* ---- 全局状态 ---- */
  const { addPendingTask, currentTaskId, setCurrentTask, getCurrentTask, retryTask, setCreatingNew } =
    useTaskStore()
  const { loadEnabledModels, modelList, showFeatureHint, setShowFeatureHint } = useModelStore()

  /* ---- 表单 ---- */
  const form = useForm<NoteFormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      platform: 'bilibili',
      quality: 'fast',
      model_name: modelList[0]?.model_name || '',
      style: 'minimal',
      video_interval: 6,
      grid_size: [2, 2],
      format: [],
    },
  })
  const currentTask = getCurrentTask()

  /* ---- 派生状态（只 watch 一次，提高性能） ---- */
  const platform = useWatch({ control: form.control, name: 'platform' }) as string
  const videoUnderstandingEnabled = useWatch({ control: form.control, name: 'video_understanding' })
  const videoUrl = useWatch({ control: form.control, name: 'video_url' })
  const editing = currentTask && currentTask.id
  
  /* ---- 自动检测平台 ---- */
  const detectPlatformFromUrl = (url: string): string | null => {
    if (!url) return null
    
    // 哔哩哔哩
    if (url.includes('bilibili.com') || url.includes('b23.tv')) {
      return 'bilibili'
    }
    // YouTube
    if (url.includes('youtube.com') || url.includes('youtu.be')) {
      return 'youtube'
    }
    // 抖音
    if (url.includes('douyin.com')) {
      return 'douyin'
    }
    // 快手
    if (url.includes('kuaishou.com')) {
      return 'kuaishou'
    }
    // 小红书 - 包含新的短链接格式
    if (url.includes('xiaohongshu.com') || url.includes('xhslink.com')) {
      return 'xiaohongshu'
    }
    
    return null
  }

  const goModelAdd = () => {
    navigate("/settings/model");
  };
  /* ---- 副作用 ---- */
  useEffect(() => {
    loadEnabledModels()

    return
  }, [])
  
  // 监听视频URL变化，自动检测并切换平台
  useEffect(() => {
    if (!editing && videoUrl) {
      const detectedPlatform = detectPlatformFromUrl(videoUrl)
      if (detectedPlatform && detectedPlatform !== platform) {
        form.setValue('platform', detectedPlatform)
        toast.success(`已自动切换到${videoPlatforms.find(p => p.value === detectedPlatform)?.label}平台`)
      }
    }
  }, [videoUrl, editing, platform])
  useEffect(() => {
    if (!currentTask) return
    const { formData } = currentTask

    console.log('currentTask.formData.platform:', formData.platform)

    form.reset({
      platform: formData.platform || 'bilibili',
      video_url: formData.video_url || '',
      model_name: formData.model_name || modelList[0]?.model_name || '',
      style: formData.style || 'minimal',
      quality: formData.quality || 'medium',
      extras: formData.extras || '',
      screenshot: formData.screenshot ?? false,
      link: formData.link ?? false,
      video_understanding: formData.video_understanding ?? false,
      video_interval: formData.video_interval ?? 4,
      grid_size: formData.grid_size ?? [3, 3],
      format: formData.format ?? [],
    })
  }, [
    // 当下面任意一个变了，就重新 reset
    currentTaskId,
    // modelList 用来兜底 model_name
    modelList.length,
    // 还要加上 formData 的各字段，或者直接 currentTask
    currentTask?.formData,
  ])

  /* ---- 帮助函数 ---- */
  const isGenerating = () => !['SUCCESS', 'FAILED', undefined].includes(getCurrentTask()?.status)
  const generating = isGenerating()
  const handleFileUpload = async (file: File, cb: (url: string) => void) => {
    const formData = new FormData()
    formData.append('file', file)
    setIsUploading(true)
    setUploadSuccess(false)

    try {
  
      const  data  = await uploadFile(formData)
        cb(data.url)
        setUploadSuccess(true)
    } catch (err) {
      console.error('上传失败:', err)
      // message.error('上传失败，请重试')
    } finally {
      setIsUploading(false)
    }
  }

  const onSubmit = async (values: NoteFormValues) => {
    console.log('✅ 表单验证通过，开始提交:', values)
    
    // 重置创建新笔记状态
    setCreatingNew(false)
    
    try {
      const selectedModel = modelList.find(m => m.model_name === values.model_name)
      if (!selectedModel) {
        toast.error('选择的模型不存在，请重新选择')
        return
      }
      
      const payload: NoteFormValues = {
        ...values,
        provider_id: selectedModel.provider_id,
        task_id: currentTaskId || '',
      }
      
      if (currentTaskId) {
        console.log('🔄 重试任务:', currentTaskId)
        retryTask(currentTaskId, payload)
        return
      }

      console.log('🚀 提交新任务:', payload)
      const data = await generateNote(payload)
      console.log('✅ 任务创建成功:', data)
      addPendingTask(data.task_id, values.platform, payload)
    } catch (error) {
      console.error('❌ 提交失败:', error)
      toast.error('笔记生成失败，请稍后重试')
    }
  }
  const onInvalid = (errors: FieldErrors<NoteFormValues>) => {
    console.warn('表单校验失败：', errors)
    // 显示具体的错误信息
    Object.keys(errors).forEach(key => {
      const error = errors[key as keyof typeof errors]
      if (error?.message) {
        console.error(`字段 ${key} 错误:`, error.message)
        toast.error(`${key}: ${error.message}`)
      }
    })
  }
  const handleCreateNew = () => {
    // 设置创建新笔记状态，防止自动选择任务
    setCreatingNew(true)
    // 清空当前任务状态
    setCurrentTask(null)
    // 重置表单到默认值
    form.reset({
      platform: 'bilibili',
      quality: 'fast',
      model_name: modelList[0]?.model_name || '',
      style: 'minimal',
      video_interval: 6,
      grid_size: [2, 2],
      format: [],
      video_url: '',
      extras: '',
      screenshot: false,
      link: false,
      video_understanding: false,
    })
    console.log('🆕 创建新笔记')
  }
  // 快速模式设置
  const applyFastMode = () => {
    form.setValue('quality', 'fast')
    form.setValue('style', 'minimal')
    form.setValue('video_understanding', false)
    form.setValue('video_interval', 8)
    form.setValue('grid_size', [2, 2])
    form.setValue('format', []) // 不包含额外格式
    toast.success('已切换到快速模式')
  }

  const applyDetailedMode = () => {
    form.setValue('quality', 'medium')
    form.setValue('style', 'detailed')
    form.setValue('video_understanding', true)
    form.setValue('video_interval', 4)
    form.setValue('grid_size', [3, 3])
    form.setValue('format', ['toc', 'summary'])
    toast.success('已切换到详细模式')
  }


  const FormButton = () => {
    const label = generating ? '正在生成…' : editing ? '重新生成' : '生成笔记'

    return (
      <div className="flex flex-col gap-3 md:gap-2">
        {/* 快速/详细模式切换 */}
        <div className="flex gap-2 md:gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={applyFastMode}
            className="flex-1 h-10 md:h-8 text-sm mobile-touch"
          >
            ⚡ 快速模式
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={applyDetailedMode}
            className="flex-1 h-10 md:h-8 text-sm mobile-touch"
          >
            📋 详细模式
          </Button>
        </div>

        {/* 主要生成按钮 */}
        <div className="flex gap-2 md:gap-2">
          <Button
            type="submit"
            className={(!editing ? 'w-full' : 'w-2/3') + ' bg-primary h-14 md:h-10 text-base md:text-sm mobile-touch'}
            disabled={generating}
          >
            {generating && <Loader2 className="mr-2 h-5 w-5 md:h-4 md:w-4 animate-spin" />}
            {label}
          </Button>

          {editing && (
            <Button 
              type="button" 
              variant="outline" 
              className="w-1/3 h-14 md:h-10 text-base md:text-sm mobile-touch" 
              onClick={handleCreateNew}
            >
              <Plus className="mr-1 md:mr-2 h-5 w-5 md:h-4 md:w-4" />
              <span className="hidden md:inline">新建笔记</span>
              <span className="md:hidden">新建</span>
            </Button>
          )}
        </div>
      </div>
    )
  }

  /* -------------------- 渲染 -------------------- */
  return (
    <div className="h-full w-full">
      <Form {...form}>
        <form onSubmit={form.handleSubmit(onSubmit, onInvalid)} className="space-y-5 md:space-y-4 px-0 md:px-0">
          {/* 顶部按钮 */}
          <FormButton></FormButton>

          {/* 视频链接 & 平台 */}
          <SectionHeader title="视频链接" tip="支持 B 站、YouTube、小红书(含xhslink.com短链接)、抖音、快手等平台，会自动检测平台" />
          <div className="flex flex-col gap-4 md:flex-row md:gap-2">
            {/* 平台选择 */}

            <FormField
              control={form.control}
              name="platform"
              render={({ field }) => (
                <FormItem className="w-full md:w-32">
                  <Select
                    disabled={!!editing}
                    value={field.value}
                    onValueChange={field.onChange}
                    defaultValue={field.value}
                  >
                    <FormControl>
                      <SelectTrigger className="w-full h-14 md:h-10 md:w-32 text-base md:text-sm mobile-touch select-trigger">
                        <SelectValue />
                      </SelectTrigger>
                    </FormControl>
                    <SelectContent>
                      {videoPlatforms?.map(p => (
                        <SelectItem key={p.value} value={p.value} className="h-14 md:h-auto">
                          <span className="text-base md:text-sm">{p.label}</span>
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <FormMessage style={{ display: 'none' }} />
                </FormItem>
              )}
            />
            {/* 链接输入 / 上传框 */}
            <FormField
              control={form.control}
              name="video_url"
              render={({ field }) => (
                <FormItem className="flex-1">
                  {platform === 'local' ? (
                    <>
                      <Input 
                        disabled={!!editing} 
                        placeholder="请输入本地视频路径" 
                        {...field} 
                        className="h-14 md:h-10 text-base md:text-sm mobile-touch form-input"
                      />
                    </>
                  ) : (
                    <Input 
                      disabled={!!editing} 
                      placeholder="请输入视频网站链接" 
                      {...field} 
                      className="h-14 md:h-10 text-base md:text-sm mobile-touch form-input"
                    />
                  )}
                  <FormMessage style={{ display: 'none' }} />
                </FormItem>
              )}
            />
          </div>

          <FormField
            control={form.control}
            name="video_url"
            render={({ field }) => (
              <FormItem className="flex-1">
                {platform === 'local' && (
                  <>
                    <div
                      className="hover:border-primary mt-3 flex h-32 md:h-40 cursor-pointer items-center justify-center rounded-lg border-2 border-dashed border-gray-300 transition-colors mobile-touch card"
                      onDragOver={e => {
                        e.preventDefault()
                        e.stopPropagation()
                      }}
                      onDrop={e => {
                        e.preventDefault()
                        const file = e.dataTransfer.files?.[0]
                        if (file) handleFileUpload(file, field.onChange)
                      }}
                      onClick={() => {
                        const input = document.createElement('input')
                        input.type = 'file'
                        input.accept = 'video/*'
                        input.onchange = e => {
                          const file = (e.target as HTMLInputElement).files?.[0]
                          if (file) handleFileUpload(file, field.onChange)
                        }
                        input.click()
                      }}
                    >
                      {isUploading ? (
                        <p className="text-center text-base md:text-sm text-blue-500 px-4">上传中，请稍候…</p>
                      ) : uploadSuccess ? (
                        <p className="text-center text-base md:text-sm text-green-500 px-4">上传成功！</p>
                      ) : (
                        <div className="text-center text-gray-500 px-4">
                          <p className="text-base md:text-sm">
                            📱 点击选择视频文件
                          </p>
                          <p className="text-sm md:text-xs text-gray-400 mt-1 hidden md:block">
                            或拖拽文件到这里上传
                          </p>
                        </div>
                      )}
                    </div>
                  </>
                )}
                <FormMessage />
              </FormItem>
            )}
          />
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5 md:gap-2">
            {/* 模型选择 */}
            {

             modelList.length>0?(     <FormField
               className="w-full"
               control={form.control}
               name="model_name"
               render={({ field }) => (
                 <FormItem>
                   <SectionHeader title="模型选择" tip="不同模型效果不同，建议自行测试" />
                   <Select
                     onOpenChange={()=>{
                       loadEnabledModels()
                     }}
                     value={field.value}
                     onValueChange={field.onChange}
                     defaultValue={field.value}
                   >
                     <FormControl>
                       <SelectTrigger className="w-full min-w-0 truncate h-14 md:h-10 text-base md:text-sm mobile-touch select-trigger">
                         <SelectValue />
                       </SelectTrigger>
                     </FormControl>
                     <SelectContent>
                       {modelList.map(m => (
                         <SelectItem key={m.id} value={m.model_name} className="h-14 md:h-auto">
                           <span className="text-base md:text-sm">{m.model_name}</span>
                         </SelectItem>
                       ))}
                     </SelectContent>
                   </Select>
                   <FormMessage />
                 </FormItem>
               )}
             />): (
               <FormItem>
                 <SectionHeader title="模型选择" tip="不同模型效果不同，建议自行测试" />
                  <Button 
                    type={'button'} 
                    variant={'outline'} 
                    onClick={()=>{goModelAdd()}}
                    className="h-14 md:h-10 text-base md:text-sm mobile-touch w-full select-trigger"
                  >
                    请先添加模型
                  </Button>
                 <FormMessage />
               </FormItem>
             )
            }

            {/* 笔记风格 */}
            <FormField
              className="w-full"
              control={form.control}
              name="style"
              render={({ field }) => (
                <FormItem>
                  <SectionHeader title="笔记风格" tip="选择生成笔记的呈现风格" />
                  <Select
                    value={field.value}
                    onValueChange={field.onChange}
                    defaultValue={field.value}
                  >
                    <FormControl>
                      <SelectTrigger className="w-full min-w-0 truncate h-14 md:h-10 text-base md:text-sm mobile-touch select-trigger">
                        <SelectValue />
                      </SelectTrigger>
                    </FormControl>
                    <SelectContent>
                      {noteStyles.map(({ label, value }) => (
                        <SelectItem key={value} value={value} className="h-14 md:h-auto">
                          <span className="text-base md:text-sm">{label}</span>
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <FormMessage />
                </FormItem>
              )}
            />
          </div>
          {/* 视频理解 */}
          <SectionHeader title="视频理解" tip="将视频截图发给多模态模型辅助分析（启用会显著增加生成时间）" />
          <div className="flex flex-col gap-2">
            <FormField
              control={form.control}
              name="video_understanding"
              render={({ field }) => (
                <FormItem>
                  <div className="flex items-center gap-2">
                    <FormLabel>启用</FormLabel>
                    <Checkbox
                      checked={videoUnderstandingEnabled}
                      onCheckedChange={v => form.setValue('video_understanding', v)}
                    />
                  </div>
                  <FormMessage />
                </FormItem>
              )}
            />

            <div className="grid grid-cols-2 gap-4">
              {/* 采样间隔 */}
              <FormField
                control={form.control}
                name="video_interval"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>采样间隔（秒）</FormLabel>
                    <Input disabled={!videoUnderstandingEnabled} type="number" {...field} />
                    <FormMessage />
                  </FormItem>
                )}
              />
              {/* 拼图大小 */}
              <FormField
                control={form.control}
                name="grid_size"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>拼图尺寸（列 × 行）</FormLabel>
                    <div className="flex items-center space-x-2">
                      <Input
                        disabled={!videoUnderstandingEnabled}
                        type="number"
                        value={field.value?.[0] || 3}
                        onChange={e => field.onChange([+e.target.value, field.value?.[1] || 3])}
                        className="w-16"
                      />
                      <span>x</span>
                      <Input
                        disabled={!videoUnderstandingEnabled}
                        type="number"
                        value={field.value?.[1] || 3}
                        onChange={e => field.onChange([field.value?.[0] || 3, +e.target.value])}
                        className="w-16"
                      />
                    </div>
                    <FormMessage />
                  </FormItem>
                )}
              />
            </div>
            <Alert
              closable
              type="warning"
              message={
                <div>
                  <strong>💡 速度提示：</strong>
                  <ul className="mt-1 ml-4 list-disc text-xs">
                    <li>视频理解功能需要多模态模型，会显著增加处理时间</li>
                    <li>使用"快速模式"可以大幅减少生成时间</li>
                    <li>减少笔记格式选项可以加快生成速度</li>
                    <li><strong>转写优化是提速的关键！</strong></li>
                  </ul>
                </div>
              }
              className="text-sm"
            />
          </div>


          {/* 笔记格式 */}
          <FormField
            control={form.control}
            name="format"
            render={({ field }) => (
              <FormItem>
                <SectionHeader title="笔记格式" tip="选择要包含的笔记元素（格式越多生成越慢）" />
                <CheckboxGroup
                  value={field.value}
                  onChange={field.onChange}
                  disabledMap={{
                    link: platform === 'local',
                    screenshot: !videoUnderstandingEnabled,
                  }}
                />
                <FormMessage />
              </FormItem>
            )}
          />

          {/* 备注 */}
          <FormField
            control={form.control}
            name="extras"
            render={({ field }) => (
              <FormItem>
                <SectionHeader title="备注" tip="可在 Prompt 结尾附加自定义说明" />
                <Textarea placeholder="笔记需要罗列出 xxx 关键点…" {...field} />
                <FormMessage />
              </FormItem>
            )}
          />
        </form>
      </Form>
    </div>
  )
}

export default NoteForm
