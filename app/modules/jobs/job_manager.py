"""
Background Job Manager

Manages background jobs for long-running tasks like channel updates.
"""

import uuid
import asyncio
from datetime import datetime
from typing import Dict, Optional, Callable, Any
from enum import Enum
from app.modules.configs.logging_config import get_logger

logger = get_logger(__name__)


class JobStatus(str, Enum):
    """Job status enumeration."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Job:
    """Represents a background job."""
    
    def __init__(self, job_id: str, task: Callable, *args, **kwargs):
        self.job_id = job_id
        self.task = task
        self.args = args
        self.kwargs = kwargs
        self.status = JobStatus.PENDING
        self.created_at = datetime.now()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.result: Optional[Any] = None
        self.error: Optional[str] = None
        self.progress: Dict[str, Any] = {}
    
    def to_dict(self) -> Dict:
        """Convert job to dictionary."""
        return {
            "job_id": self.job_id,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "result": self.result,
            "error": self.error,
            "progress": self.progress,
        }


class JobManager:
    """
    Singleton job manager for tracking background jobs.
    """
    
    _instance: Optional["JobManager"] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(JobManager, cls).__new__(cls)
            cls._instance._jobs: Dict[str, Job] = {}
        return cls._instance
    
    def create_job(self, task: Callable, *args, **kwargs) -> str:
        """
        Create a new job.
        
        Args:
            task: Function to execute
            *args: Positional arguments for the task
            **kwargs: Keyword arguments for the task
            
        Returns:
            Job ID
        """
        job_id = str(uuid.uuid4())
        job = Job(job_id, task, *args, **kwargs)
        self._jobs[job_id] = job
        logger.info(f"Created job {job_id} for task {task.__name__}")
        return job_id
    
    def get_job(self, job_id: str) -> Optional[Job]:
        """Get job by ID."""
        return self._jobs.get(job_id)
    
    def get_job_status(self, job_id: str) -> Optional[Dict]:
        """Get job status as dictionary."""
        job = self.get_job(job_id)
        return job.to_dict() if job else None
    
    async def run_job(self, job_id: str):
        """
        Run a job asynchronously.
        
        Args:
            job_id: Job ID to run
        """
        job = self.get_job(job_id)
        if not job:
            logger.error(f"Job {job_id} not found")
            return
        
        if job.status != JobStatus.PENDING:
            logger.warning(f"Job {job_id} is not in PENDING status: {job.status}")
            return
        
        job.status = JobStatus.RUNNING
        job.started_at = datetime.now()
        logger.info(f"Starting job {job_id}")
        
        try:
            # Run the task in a thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            
            # If task needs job_id as first parameter, inject it
            if job.task.__name__ == "run_pipeline_with_job" or "job_id" in job.task.__code__.co_varnames[:2]:
                # Pass job_id as first argument
                result = await loop.run_in_executor(None, job.task, job_id, *job.args, **job.kwargs)
            elif asyncio.iscoroutinefunction(job.task):
                result = await job.task(*job.args, **job.kwargs)
            else:
                result = await loop.run_in_executor(None, job.task, *job.args, **job.kwargs)
            
            job.result = result
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now()
            logger.info(f"Job {job_id} completed successfully")
            
        except Exception as e:
            job.status = JobStatus.FAILED
            job.error = str(e)
            job.completed_at = datetime.now()
            logger.error(f"Job {job_id} failed: {str(e)}", exc_info=True)
    
    def update_progress(self, job_id: str, progress: Dict[str, Any]):
        """Update job progress."""
        job = self.get_job(job_id)
        if job:
            job.progress.update(progress)
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a job."""
        job = self.get_job(job_id)
        if job and job.status in [JobStatus.PENDING, JobStatus.RUNNING]:
            job.status = JobStatus.CANCELLED
            logger.info(f"Job {job_id} cancelled")
            return True
        return False
    
    def cleanup_old_jobs(self, max_age_hours: int = 24):
        """Clean up old completed/failed jobs."""
        cutoff = datetime.now().timestamp() - (max_age_hours * 3600)
        jobs_to_remove = [
            job_id for job_id, job in self._jobs.items()
            if job.completed_at and job.completed_at.timestamp() < cutoff
        ]
        for job_id in jobs_to_remove:
            del self._jobs[job_id]
        logger.info(f"Cleaned up {len(jobs_to_remove)} old jobs")


# Global job manager instance
job_manager = JobManager()

