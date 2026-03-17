import { FC, useMemo } from 'react'
import { useTaskStore } from '@/store/taskStore'

interface Step {
  label: string
  key: string
  Icon?: React.ReactNode // 加一个可选的 Lottie 动画
}

interface StepBarProps {
  steps: Step[]
  currentStep: string
}

const StepBar: FC<StepBarProps> = ({ steps, currentStep }) => {
  const currentIndex = steps.findIndex(step => step.key === currentStep)
  const getCurrentTask = useTaskStore(state => state.getCurrentTask)
  const currentTask = getCurrentTask()



  return (
    <div className="w-full space-y-4">
      {/* 总体进度条 */}
      <div className="flex w-full items-center justify-between">
        {steps.map((step, index) => {
          const isActive = index <= currentIndex
          const isCurrent = index === currentIndex
          const isCompleted = index < currentIndex
          
          return (
            <div key={step.key} className="relative flex flex-1 flex-col items-center">
              {/* 圆圈 */}
              <div className="relative flex flex-col items-center justify-center">
                <div
                  className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-bold transition-all ${
                    isCompleted 
                      ? 'bg-green-500 text-white' 
                      : isCurrent 
                      ? 'bg-primary text-white animate-pulse' 
                      : 'bg-gray-300 text-gray-600'
                  }`}
                >
                  {isCompleted ? '✓' : index + 1}
                </div>
                
                {/* 当前步骤显示动画 */}
                {isCurrent && step.Icon && (
                  <div className="absolute top-10 h-16 w-16">{step.Icon}</div>
                )}
              </div>

              {/* 步骤名称 */}
              <div className={`mt-4 text-center text-xs ${
                isCurrent ? 'text-primary font-semibold' : 'text-gray-700'
              }`}>
                {step.label}
              </div>

              {/* 连接线 */}
              {index < steps.length - 1 && (
                <div className={`absolute top-4 left-8 right-0 h-0.5 transition-all ${
                  isCompleted ? 'bg-green-500' : isCurrent ? 'bg-primary' : 'bg-gray-300'
                }`} style={{ zIndex: -1 }}></div>
              )}
            </div>
          )
        })}
      </div>


    </div>
  )
}

export default StepBar
