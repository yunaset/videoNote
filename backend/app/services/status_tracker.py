"""
状态跟踪器实现
提供任务状态管理和持久化
"""
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

from app.core.interfaces import StatusTracker
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class FileStatusTracker(StatusTracker):
    """基于文件的状态跟踪器"""
    
    def __init__(self, config=None):
        self.config = config or get_settings()
        self.output_dir = Path(self.config.note_output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logger
    
    def update_status(
        self, 
        task_id: str, 
        status: str, 
        progress: Optional[int] = None,
        message: Optional[str] = None
    ) -> None:
        """更新任务状态"""
        if not task_id:
            return
        
        status_file = self.output_dir / f"{task_id}.status.json"
        
        # 构建状态数据
        data = {
            "task_id": task_id,
            "status": status,
            "updated_at": datetime.now().isoformat(),
        }
        
        if message:
            data["message"] = message
        if progress is not None:
            data["progress"] = progress
        
        try:
            # 原子写入
            temp_file = status_file.with_suffix('.tmp')
            with temp_file.open('w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            temp_file.replace(status_file)
            
            self.logger.debug(f"状态更新成功: {task_id} -> {status}")
            
        except Exception as e:
            self.logger.error(f"更新状态失败 ({task_id}): {e}")
            
            # 备用写入
            try:
                with status_file.open('w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False)
            except Exception as fallback_error:
                self.logger.error(f"备用写入也失败: {fallback_error}")
    
    def get_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态"""
        if not task_id:
            return None
        
        status_file = self.output_dir / f"{task_id}.status.json"
        
        if not status_file.exists():
            return None
        
        try:
            with status_file.open('r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"读取状态文件失败 ({task_id}): {e}")
            return None
    
    def delete_status(self, task_id: str) -> bool:
        """删除任务状态"""
        if not task_id:
            return False
        
        status_file = self.output_dir / f"{task_id}.status.json"
        
        try:
            if status_file.exists():
                status_file.unlink()
                self.logger.debug(f"状态文件已删除: {task_id}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"删除状态文件失败 ({task_id}): {e}")
            return False
    
    def get_all_statuses(self) -> Dict[str, Dict[str, Any]]:
        """获取所有任务状态"""
        statuses = {}
        
        try:
            for status_file in self.output_dir.glob("*.status.json"):
                task_id = status_file.stem
                status_data = self.get_status(task_id)
                if status_data:
                    statuses[task_id] = status_data
        except Exception as e:
            self.logger.error(f"获取所有状态失败: {e}")
        
        return statuses
    
    def cleanup_old_statuses(self, max_age_hours: int = 24) -> int:
        """清理旧的状态文件"""
        from datetime import timedelta
        
        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
        cleaned_count = 0
        
        try:
            for status_file in self.output_dir.glob("*.status.json"):
                try:
                    # 检查文件修改时间
                    if status_file.stat().st_mtime < cutoff_time.timestamp():
                        status_file.unlink()
                        cleaned_count += 1
                        self.logger.debug(f"清理旧状态文件: {status_file.name}")
                except Exception as e:
                    self.logger.warning(f"清理文件失败 {status_file}: {e}")
        except Exception as e:
            self.logger.error(f"清理状态文件失败: {e}")
        
        if cleaned_count > 0:
            self.logger.info(f"已清理 {cleaned_count} 个旧状态文件")
        
        return cleaned_count


class RedisStatusTracker(StatusTracker):
    """基于Redis的状态跟踪器（可选实现）"""
    
    def __init__(self, redis_client, config=None):
        self.redis_client = redis_client
        self.config = config or get_settings()
        self.logger = logger
        self.key_prefix = "bilinote:status:"
        self.default_ttl = 86400  # 24小时
    
    def update_status(
        self, 
        task_id: str, 
        status: str, 
        progress: Optional[int] = None,
        message: Optional[str] = None
    ) -> None:
        """更新任务状态"""
        if not task_id:
            return
        
        key = f"{self.key_prefix}{task_id}"
        data = {
            "task_id": task_id,
            "status": status,
            "updated_at": datetime.now().isoformat(),
        }
        
        if message:
            data["message"] = message
        if progress is not None:
            data["progress"] = progress
        
        try:
            self.redis_client.setex(
                key,
                self.default_ttl,
                json.dumps(data, ensure_ascii=False)
            )
            self.logger.debug(f"Redis状态更新成功: {task_id} -> {status}")
        except Exception as e:
            self.logger.error(f"Redis状态更新失败 ({task_id}): {e}")
    
    def get_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态"""
        if not task_id:
            return None
        
        key = f"{self.key_prefix}{task_id}"
        
        try:
            data = self.redis_client.get(key)
            if data:
                return json.loads(data)
        except Exception as e:
            self.logger.error(f"Redis获取状态失败 ({task_id}): {e}")
        
        return None
    
    def delete_status(self, task_id: str) -> bool:
        """删除任务状态"""
        if not task_id:
            return False
        
        key = f"{self.key_prefix}{task_id}"
        
        try:
            result = self.redis_client.delete(key)
            return result > 0
        except Exception as e:
            self.logger.error(f"Redis删除状态失败 ({task_id}): {e}")
            return False


class CompositeStatusTracker(StatusTracker):
    """复合状态跟踪器，同时使用文件和Redis"""
    
    def __init__(self, primary: StatusTracker, secondary: StatusTracker):
        self.primary = primary
        self.secondary = secondary
        self.logger = logger
    
    def update_status(
        self, 
        task_id: str, 
        status: str, 
        progress: Optional[int] = None,
        message: Optional[str] = None
    ) -> None:
        """更新状态到两个跟踪器"""
        # 主跟踪器
        try:
            self.primary.update_status(task_id, status, progress, message)
        except Exception as e:
            self.logger.error(f"主状态跟踪器更新失败: {e}")
        
        # 备用跟踪器
        try:
            self.secondary.update_status(task_id, status, progress, message)
        except Exception as e:
            self.logger.warning(f"备用状态跟踪器更新失败: {e}")
    
    def get_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """优先从主跟踪器获取状态"""
        # 先尝试主跟踪器
        try:
            status = self.primary.get_status(task_id)
            if status:
                return status
        except Exception as e:
            self.logger.warning(f"主状态跟踪器获取失败: {e}")
        
        # 备用跟踪器
        try:
            return self.secondary.get_status(task_id)
        except Exception as e:
            self.logger.error(f"备用状态跟踪器获取失败: {e}")
            return None


def create_status_tracker(config=None) -> StatusTracker:
    """创建状态跟踪器实例"""
    config = config or get_settings()
    
    # 默认使用文件跟踪器
    file_tracker = FileStatusTracker(config)
    
    # 如果配置了Redis，则使用复合跟踪器
    if config.redis_url:
        try:
            import redis
            redis_client = redis.from_url(config.redis_url)
            redis_tracker = RedisStatusTracker(redis_client, config)
            return CompositeStatusTracker(redis_tracker, file_tracker)
        except ImportError:
            logger.warning("Redis库未安装，使用文件状态跟踪器")
        except Exception as e:
            logger.warning(f"Redis连接失败，使用文件状态跟踪器: {e}")
    
    return file_tracker


# 全局状态跟踪器实例
default_status_tracker = create_status_tracker()