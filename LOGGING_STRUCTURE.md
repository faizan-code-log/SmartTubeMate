# Logging Structure & Organization

## Overview

The project now uses a **centralized logging configuration** that organizes logs by component/functionality. This provides better organization, easier debugging, and automatic log rotation.

## Log File Organization

Logs are organized into **multiple specialized files** by component:

```
app/logs/
├── app.log              # Main application logs
├── api.log              # API endpoint logs
├── database.log         # Database operations
├── pipeline.log         # Channel update pipeline
├── audio.log            # Audio download operations
├── transcription.log    # Video transcription
├── ingestion.log        # Vector database ingestion
├── chat.log             # Chat/conversation operations
├── jobs.log             # Background job management
└── errors.log           # All ERROR and CRITICAL messages (centralized)
```

### Why Multiple Files?

1. **Separation of Concerns**: Each component has its own log file, making it easier to debug specific issues
2. **Performance**: Smaller, focused log files are faster to search and analyze
3. **Maintenance**: Easier to archive or delete logs for specific components
4. **Error Tracking**: All errors are also logged to `errors.log` for quick error monitoring

## Configuration

### Centralized Setup

All logging is configured in `app/modules/configs/logging_config.py`:

- **Automatic initialization**: Logging is set up when the module is imported
- **Log rotation**: Files rotate at 10MB, keeping 5 backup files
- **Consistent formatting**: All logs use the same format with timestamps, module names, and line numbers
- **Environment-based levels**: Set log level via `LOG_LEVEL` environment variable (default: INFO)

### Log Format

```
%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s
```

Example:
```
2025-11-12 23:16:59 - app.modules.update_channel.yt_audio - INFO - [yt_audio.py:137] - Downloading audio from: https://youtube.com/watch?v=...
```

### Error Log Format

Errors include additional context:
```
%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(funcName)s() - %(message)s
```

## Usage

### In Your Code

1. **Import the logger**:
   ```python
   from app.modules.configs.logging_config import get_logger
   
   logger = get_logger(__name__)
   ```

2. **Use the logger**:
   ```python
   logger.info("Processing video...")
   logger.error("Failed to download", exc_info=True)
   logger.warning("Format not available")
   logger.debug("Debug information")
   ```

### Important Notes

- **Import early**: Import `logging_config` early in your application startup (e.g., in `app.py`)
- **Use `exc_info=True`**: For exceptions, use `logger.error(..., exc_info=True)` to include stack traces
- **Module name**: Always use `__name__` when calling `get_logger()` to get proper module identification

## Log Levels

- **DEBUG**: Detailed information for diagnosing problems
- **INFO**: General informational messages (default)
- **WARNING**: Warning messages for potential issues
- **ERROR**: Error messages for failures
- **CRITICAL**: Critical errors that may cause the application to stop

Set via environment variable:
```bash
export LOG_LEVEL=DEBUG  # or INFO, WARNING, ERROR, CRITICAL
```

## Log Rotation

- **Max file size**: 10MB per log file
- **Backup count**: 5 backup files (e.g., `app.log.1`, `app.log.2`, etc.)
- **Automatic**: Rotation happens automatically when files exceed the size limit

## Suppressed Loggers

The following noisy loggers are suppressed to reduce log clutter:

- `watchfiles.main` → ERROR level only
- `chromadb` → WARNING level and above
- `chromadb.telemetry` → ERROR level only
- `urllib3` → WARNING level and above
- `httpx` → WARNING level and above

## Migration from Old Logging

### Before (Old Pattern)
```python
import logging

logging.basicConfig(
    filename="./app/logs/myapp.log",
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)
```

### After (New Pattern)
```python
from app.modules.configs.logging_config import get_logger

logger = get_logger(__name__)
```

## Benefits

1. ✅ **No conflicts**: Single configuration point prevents `basicConfig()` conflicts
2. ✅ **Better organization**: Component-specific log files
3. ✅ **Automatic rotation**: Prevents log files from growing too large
4. ✅ **Consistent formatting**: All logs follow the same format
5. ✅ **Error aggregation**: All errors in one place (`errors.log`)
6. ✅ **Environment-aware**: Easy to change log levels per environment
7. ✅ **Production-ready**: Proper log rotation and management

## File Locations

- **Configuration**: `app/modules/configs/logging_config.py`
- **Log directory**: `app/logs/` (created automatically)
- **Import in app**: `app/app.py` (imported early)

## Troubleshooting

### Logs not appearing?

1. Check that `logging_config` is imported early in `app.py`
2. Verify `app/logs/` directory exists and is writable
3. Check log level settings (may be filtering out messages)

### Too many log files?

- All component logs are separate by design
- Use `errors.log` for quick error monitoring
- Archive old logs periodically

### Need to change log level?

Set environment variable:
```bash
export LOG_LEVEL=DEBUG
```

Or modify `get_log_level()` in `logging_config.py`.

