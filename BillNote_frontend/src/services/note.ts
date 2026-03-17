import request from '@/utils/request'
import toast from 'react-hot-toast'
import axios from 'axios'

export const generateNote = async (data: {
  video_url: string
  platform: string
  quality: string
  model_name: string
  provider_id: string
  task_id?: string
  format: Array<string>
  style: string
  extras?: string
  video_understand?: boolean
  video_interval?: number
  grid_size: Array<number>
}) => {
  try {
    console.log('generateNote', data)
    const response = await request.post('/generate_note', data)

    if (!response) {
      if (response.data.msg) {
        toast.error(response.data.msg)
      }
      return null
    }
    toast.success('笔记生成任务已提交！')

    console.log('res', response)
    // 成功提示

    return response
  } catch (e: any) {
    console.error('❌ 请求出错', e)

    // 错误提示
    // toast.error('笔记生成失败，请稍后重试')

    throw e // 抛出错误以便调用方处理
  }
}

export const delete_task = async ({ video_id, platform }) => {
  try {
    const data = {
      video_id,
      platform,
    }
    const res = await request.post('/delete_task', data)


      toast.success('任务已成功删除')
      return res
  } catch (e) {
    toast.error('请求异常，删除任务失败')
    console.error('❌ 删除任务失败:', e)
    throw e
  }
}

export const get_task_status = async (task_id: string) => {
  try {
    // 成功提示

    return await request.get('/task_status/' + task_id)
  } catch (e) {
    console.error('❌ 请求出错', e)

    // 错误提示
    toast.error('笔记生成失败，请稍后重试')

    throw e // 抛出错误以便调用方处理
  }
}

export const saveToSiYuan = async (data: {
  title: string
  markdown: string
}) => {
  try {
    console.log('saveToSiYuan', data)
    
    const response = await axios.post('/siyuan-api/filetree/createDocWithMd', {
      notebook: '20250901010204-n5q19dj',
      path: data.title,
      markdown: data.markdown
    }, {
      headers: {
        'Authorization': 'Token yunaset',
        'Content-Type': 'application/json'
      },
      timeout: 10000
    })

    if (response.data.code === 0) {
      toast.success('笔记已成功保存到思源笔记')
      return response.data
    } else {
      throw new Error(response.data.msg || '保存失败')
    }
  } catch (e: any) {
    console.error('❌ 保存到思源笔记失败', e)
    
    if (e.code === 'ECONNREFUSED' || e.message?.includes('Network Error') || e.response?.status === 502) {
      toast.error('无法连接到思源笔记，请确保思源笔记正在运行')
    } else {
      toast.error(e.response?.data?.msg || e.message || '保存到思源笔记失败，请稍后重试')
    }
    
    throw e
  }
}
