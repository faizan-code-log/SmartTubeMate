"""
Database Connection Manager

Production-ready database connection management with:
- Connection pooling
- Retry logic
- Health checks
- Proper session management
- Transaction handling
"""

import os
from app.modules.configs.logging_config import get_logger
import time
from contextlib import contextmanager
from typing import Generator, Optional
from functools import wraps

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import sessionmaker, Session, scoped_session
from sqlalchemy.pool import QueuePool
from sqlalchemy.exc import OperationalError, DisconnectionError

from app.config import dbConnection

logger = get_logger(__name__)


class DatabaseConfig:
    """Database configuration with environment variable support."""
    
    def __init__(self):
        self.user = os.getenv("DB_USER", dbConnection["DB_USER"])
        self.password = os.getenv("DB_PASSWORD", dbConnection["DB_PASSWORD"])
        self.host = os.getenv("DB_HOST", dbConnection["DB_HOST"])
        self.port = int(os.getenv("DB_PORT", dbConnection["DB_PORT"]))
        self.database = os.getenv("DB_NAME", dbConnection["DB_NAME"])
        self.schema = os.getenv("DB_SCHEMA", dbConnection["DB_SCHEMA"])
        
        # Connection pool settings
        self.pool_size = int(os.getenv("DB_POOL_SIZE", "10"))
        self.max_overflow = int(os.getenv("DB_MAX_OVERFLOW", "20"))
        self.pool_timeout = int(os.getenv("DB_POOL_TIMEOUT", "30"))
        self.pool_recycle = int(os.getenv("DB_POOL_RECYCLE", "3600"))  # 1 hour
        self.pool_pre_ping = os.getenv("DB_POOL_PRE_PING", "true").lower() == "true"
        
        # Retry settings
        self.max_retries = int(os.getenv("DB_MAX_RETRIES", "3"))
        self.retry_delay = float(os.getenv("DB_RETRY_DELAY", "1.0"))
    
    @property
    def connection_url(self) -> URL:
        """Create database connection URL."""
        return URL.create(
            drivername="postgresql+psycopg2",
            username=self.user,
            password=self.password,
            host=self.host,
            port=self.port,
            database=self.database,
        )


class DatabaseManager:
    """
    Singleton database connection manager.
    
    Manages database connections with pooling, retry logic, and health checks.
    """
    
    _instance: Optional["DatabaseManager"] = None
    _lock = None
    
    def __new__(cls):
        import threading
        if cls._lock is None:
            cls._lock = threading.Lock()
        
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(DatabaseManager, cls).__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if not hasattr(self, "_initialized") or not self._initialized:
            self.config = DatabaseConfig()
            self._engine: Optional[Engine] = None
            self._session_factory: Optional[sessionmaker] = None
            self._scoped_session: Optional[scoped_session] = None
            self._initialize_engine()
            self._initialized = True
    
    def _initialize_engine(self):
        """Initialize database engine with connection pooling."""
        try:
            logger.info(f"Initializing database connection to {self.config.host}:{self.config.port}/{self.config.database}")
            
            self._engine = create_engine(
                self.config.connection_url,
                poolclass=QueuePool,
                pool_size=self.config.pool_size,
                max_overflow=self.config.max_overflow,
                pool_timeout=self.config.pool_timeout,
                pool_recycle=self.config.pool_recycle,
                pool_pre_ping=self.config.pool_pre_ping,
                echo=os.getenv("DB_ECHO", "false").lower() == "true",
                future=True,
            )
            
            # Add connection event listeners
            self._setup_event_listeners()
            
            # Create session factory
            self._session_factory = sessionmaker(
                bind=self._engine,
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
            )
            
            # Create scoped session for thread-local sessions
            self._scoped_session = scoped_session(self._session_factory)
            
            logger.info("Database connection initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize database connection: {str(e)}")
            raise
    
    def _setup_event_listeners(self):
        """Setup SQLAlchemy event listeners for connection management."""
        
        @event.listens_for(self._engine, "connect")
        def set_search_path(dbapi_conn, connection_record):
            """Set search path to schema on connection."""
            with dbapi_conn.cursor() as cursor:
                cursor.execute(f'SET search_path TO "{self.config.schema}"')
        
        @event.listens_for(self._engine, "checkout")
        def receive_checkout(dbapi_conn, connection_record, connection_proxy):
            """Log connection checkout."""
            logger.debug("Connection checked out from pool")
        
        @event.listens_for(self._engine, "checkin")
        def receive_checkin(dbapi_conn, connection_record):
            """Log connection checkin."""
            logger.debug("Connection returned to pool")
    
    @property
    def engine(self) -> Engine:
        """Get database engine."""
        if self._engine is None:
            raise RuntimeError("Database engine not initialized")
        return self._engine
    
    def get_session(self) -> Session:
        """Get a new database session."""
        if self._scoped_session is None:
            raise RuntimeError("Session factory not initialized")
        return self._scoped_session()
    
    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """
        Context manager for database sessions with automatic transaction handling.
        
        Usage:
            with db_manager.session_scope() as session:
                # Use session here
                pass
            # Session is automatically committed or rolled back
        """
        session = self.get_session()
        try:
            yield session
            session.commit()
            logger.debug("Transaction committed")
        except Exception as e:
            session.rollback()
            logger.error(f"Transaction rolled back due to error: {str(e)}")
            raise
        finally:
            session.close()
    
    def health_check(self) -> bool:
        """Check database connection health."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.error(f"Database health check failed: {str(e)}")
            return False
    
    def retry_on_disconnect(self, func):
        """Decorator to retry database operations on connection errors."""
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(self.config.max_retries):
                try:
                    return func(*args, **kwargs)
                except (OperationalError, DisconnectionError) as e:
                    last_exception = e
                    if attempt < self.config.max_retries - 1:
                        wait_time = self.config.retry_delay * (2 ** attempt)  # Exponential backoff
                        logger.warning(
                            f"Database connection error (attempt {attempt + 1}/{self.config.max_retries}): "
                            f"{str(e)}. Retrying in {wait_time}s..."
                        )
                        time.sleep(wait_time)
                    else:
                        logger.error(f"Max retries reached. Failed to execute database operation: {str(e)}")
            raise last_exception
        return wrapper
    
    def close(self):
        """Close all database connections."""
        if self._scoped_session:
            self._scoped_session.remove()
        if self._engine:
            self._engine.dispose()
        logger.info("Database connections closed")


# Global database manager instance
_db_manager: Optional[DatabaseManager] = None


def get_db_manager() -> DatabaseManager:
    """Get global database manager instance."""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
    return _db_manager


def get_db_session() -> Generator[Session, None, None]:
    """
    Get database session generator (backward compatible).
    
    This maintains backward compatibility with existing code that uses:
        for session in get_db_session():
            # use session
    """
    manager = get_db_manager()
    session = manager.get_session()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error(f"Database session error: {str(e)}")
        raise
    finally:
        session.close()


# Export for backward compatibility - will be set after initialization
ENGINE = None
Session = None

def _initialize_exports():
    """Initialize ENGINE and Session exports after manager is created."""
    global ENGINE, Session
    manager = get_db_manager()
    ENGINE = manager.engine
    Session = manager._session_factory

# Initialize exports
_initialize_exports()

