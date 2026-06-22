"""
Task Orchestrator
Pipeline-based task execution with progress callback support
"""
import logging
import time
from datetime import datetime

logger = logging.getLogger(__name__)

class TaskStage:
    """Represents a single stage in the pipeline."""
    
    def __init__(self, name, func, description=""):
        self.name = name
        self.func = func
        self.description = description or name
        self.status = "pending"  # pending, running, completed, failed, skipped
        self.result = None
        self.error = None
        self.duration = 0

class Orchestrator:
    """Pipeline task orchestrator for sequential execution."""
    
    def __init__(self):
        self.stages = []
        self.is_running = False
        self._start_time = None
        self._stage_times = []
    
    def add_stage(self, name, func, description=""):
        """Add a stage to the pipeline."""
        stage = TaskStage(name, func, description)
        self.stages.append(stage)
        logger.debug(f"Added stage: {name}")
        return self
    
    def clear(self):
        """Clear all stages."""
        self.stages.clear()
        self._stage_times.clear()
    
    def get_total_stages(self):
        """Get total number of stages."""
        return len(self.stages)
    
    def _default_progress(self, current, total, message):
        """Default progress handler (logging only)."""
        logger.info(f"[{current}/{total}] {message}")
    
    def run(self, progress_callback=None):
        """
        Execute all stages in order.
        
        Args:
            progress_callback: Callable(current_stage, total_stages, message)
            
        Returns:
            dict with execution results
        """
        if self.is_running:
            logger.warning("Orchestrator is already running")
            return {"error": "Already running"}
        
        if not self.stages:
            logger.warning("No stages to run")
            return {"stages": [], "success": True, "note": "No stages"}
        
        callback = progress_callback or self._default_progress
        self.is_running = True
        self._start_time = time.time()
        
        total = len(self.stages)
        results = []
        all_success = True
        
        logger.info(f"=== Orchestrator starting: {total} stages ===")
        
        for i, stage in enumerate(self.stages):
            current = i + 1
            stage.status = "running"
            stage_start = time.time()
            
            try:
                # Report progress
                callback(current, total, stage.description)
                
                # Execute stage function
                logger.info(f"Running stage [{current}/{total}]: {stage.name}")
                result = stage.func(
                    progress_callback=lambda c, t, m: callback(c, t, m)
                )
                
                stage.duration = time.time() - stage_start
                stage.result = result
                stage.status = "completed"
                
                results.append({
                    "name": stage.name,
                    "status": "completed",
                    "duration": round(stage.duration, 2),
                    "result": result
                })
                
                logger.info(f"Stage completed [{current}/{total}]: {stage.name} ({stage.duration:.1f}s)")
                
            except Exception as e:
                stage.duration = time.time() - stage_start
                stage.error = str(e)
                stage.status = "failed"
                all_success = False
                
                results.append({
                    "name": stage.name,
                    "status": "failed",
                    "duration": round(stage.duration, 2),
                    "error": str(e)
                })
                
                logger.error(f"Stage failed [{current}/{total}]: {stage.name} - {e}")
                
                # Continue pipeline (don't break on error)
                callback(current, total, f"FAILED: {stage.description} - {e}")
        
        total_duration = time.time() - self._start_time
        self.is_running = False
        
        summary = {
            "stages": results,
            "total": total,
            "completed": sum(1 for r in results if r["status"] == "completed"),
            "failed": sum(1 for r in results if r["status"] == "failed"),
            "success": all_success,
            "total_duration": round(total_duration, 2),
            "timestamp": datetime.now().isoformat()
        }
        
        logger.info(f"=== Orchestrator finished: {summary['completed']}/{total} completed, "
                    f"{summary['failed']} failed ({total_duration:.1f}s) ===")
        
        return summary

def create_default_pipeline(orchestrator, modules, products=None):
    """Create the default cleanup pipeline."""
    # scan is already done before pipeline
    
    if products:
        orchestrator.add_stage(
            "uninstall_products",
            lambda cb=None: modules["guid_uninstall"].uninstall_batch(products, cb),
            "Uninstalling Autodesk products..."
        )
    
    orchestrator.add_stage(
        "stop_services",
        lambda cb=None: modules["service_control"].stop_and_delete_services(cb),
        "Stopping Autodesk services..."
    )
    
    orchestrator.add_stage(
        "cleanup_odis",
        lambda cb=None: modules["odis_engine"].cleanup_odis(cb),
        "Cleaning ODIS..."
    )
    
    orchestrator.add_stage(
        "reset_licensing",
        lambda cb=None: modules["licensing_reset"].run_licensing_reset(cb),
        "Resetting licensing..."
    )
    
    orchestrator.add_stage(
        "safe_cleanup",
        lambda cb=None: modules["safe_cleaner"].run_safe_cleanup(cb),
        "Safe cleanup Autodesk directories..."
    )
    
    orchestrator.add_stage(
        "registry_cleanup",
        lambda cb=None: modules["registry_cleaner"].clean_autodesk_registry(cb),
        "Cleaning registry..."
    )
    
    orchestrator.add_stage(
        "installer_fix",
        lambda cb=None: modules["installer_fix"].run_installer_fix(cb),
        "Fixing installer..."
    )
    
    orchestrator.add_stage(
        "env_rebuild",
        lambda cb=None: modules["env_rebuilder"].run_env_rebuild(cb),
        "Rebuilding environment..."
    )
    
    return orchestrator
