#!/usr/bin/env python3
"""
Launcher script for SmartTubeMate FastAPI application
"""
import uvicorn

if __name__ == "__main__":
    # Use import string format for reload to work properly
    # Format: "module.path:variable_name"
    uvicorn.run(
        "app.app:app",
        host="0.0.0.0",  # Changed to 0.0.0.0 to allow connections from other devices
        port=8000,
        reload=True,
        log_level="info"
    )
