#!/usr/bin/env python3
"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║                           THINKMATE v2.0                                       ║
║                   A Cognitive Companion for Hard Decisions                     ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║                                                                               ║
║  v2.0 ENHANCEMENTS:                                                           ║
║    • Performance: Caching, parallel processing, async operations              ║
║    • Visualization: Real-time cognitive state and pattern visualization       ║
║    • Plugin System: Third-party module support with hot-reloading             ║
║    • Cloud Ready: Distributed processing, Redis caching, WebSocket support    ║
║                                                                               ║
║  License: MIT - Free forever, for everyone                                    ║
║                                                                               ║
╚═══════════════════════════════════════════════════════════════════════════════╝
"""

import json
import time
import re
import hashlib
import asyncio
import threading
import importlib
import importlib.util
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Callable, Set
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from functools import lru_cache, wraps
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from abc import ABC, abstractmethod
import sqlite3
import queue
import weakref


# =============================================================================
# PERFORMANCE: CACHING SYSTEM
# =============================================================================

class CacheBackend(ABC):
    """Abstract cache backend - supports local and distributed caching."""
    
    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        pass
    
    @abstractmethod
    def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        pass
    
    @abstractmethod
    def delete(self, key: str) -> None:
        pass
    
    @abstractmethod
    def clear(self) -> None:
        pass


class LocalCache(CacheBackend):
    """Fast in-memory LRU cache with TTL support."""
    
    def __init__(self, max_size: int = 10000):
        self._cache: Dict[str, Tuple[Any, float]] = {}
        self._max_size = max_size
        self._lock = threading.RLock()
        self._hits = 0
        self._misses = 0
    
    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            if key in self._cache:
                value, expiry = self._cache[key]
                if expiry > time.time():
                    self._hits += 1
                    # Move to end (LRU)
                    del self._cache[key]
                    self._cache[key] = (value, expiry)
                    return value
                else:
                    del self._cache[key]
            self._misses += 1
            return None
    
    def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        with self._lock:
            # Evict if at capacity
            if len(self._cache) >= self._max_size:
                # Remove oldest 10%
                to_remove = list(self._cache.keys())[:self._max_size // 10]
                for k in to_remove:
                    del self._cache[k]
            
            self._cache[key] = (value, time.time() + ttl)
    
    def delete(self, key: str) -> None:
        with self._lock:
            self._cache.pop(key, None)
    
    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
    
    @property
    def stats(self) -> Dict[str, Any]:
        total = self._hits + self._misses
        return {
            'hits': self._hits,
            'misses': self._misses,
            'hit_rate': self._hits / total if total > 0 else 0,
            'size': len(self._cache),
            'max_size': self._max_size
        }


class RedisCache(CacheBackend):
    """Redis-based distributed cache for cloud deployment."""
    
    def __init__(self, host: str = 'localhost', port: int = 6379, db: int = 0):
        self._host = host
        self._port = port
        self._db = db
        self._client = None
        self._prefix = 'thinkmate:'
    
    def _get_client(self):
        if self._client is None:
            try:
                import redis
                self._client = redis.Redis(
                    host=self._host, 
                    port=self._port, 
                    db=self._db,
                    decode_responses=True
                )
            except ImportError:
                print("Warning: redis package not installed. Using local cache fallback.")
                return None
        return self._client
    
    def get(self, key: str) -> Optional[Any]:
        client = self._get_client()
        if client:
            try:
                value = client.get(self._prefix + key)
                if value:
                    return json.loads(value)
            except Exception:
                pass
        return None
    
    def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        client = self._get_client()
        if client:
            try:
                client.setex(self._prefix + key, ttl, json.dumps(value))
            except Exception:
                pass
    
    def delete(self, key: str) -> None:
        client = self._get_client()
        if client:
            try:
                client.delete(self._prefix + key)
            except Exception:
                pass
    
    def clear(self) -> None:
        client = self._get_client()
        if client:
            try:
                keys = client.keys(self._prefix + '*')
                if keys:
                    client.delete(*keys)
            except Exception:
                pass


class HybridCache(CacheBackend):
    """Two-tier cache: fast local + distributed Redis."""
    
    def __init__(self, local_size: int = 5000, redis_config: Dict = None):
        self._local = LocalCache(max_size=local_size)
        self._redis = RedisCache(**(redis_config or {})) if redis_config else None
    
    def get(self, key: str) -> Optional[Any]:
        # Try local first
        value = self._local.get(key)
        if value is not None:
            return value
        
        # Try Redis
        if self._redis:
            value = self._redis.get(key)
            if value is not None:
                # Populate local cache
                self._local.set(key, value, ttl=300)
                return value
        
        return None
    
    def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        self._local.set(key, value, ttl=min(ttl, 300))  # Local TTL capped
        if self._redis:
            self._redis.set(key, value, ttl)
    
    def delete(self, key: str) -> None:
        self._local.delete(key)
        if self._redis:
            self._redis.delete(key)
    
    def clear(self) -> None:
        self._local.clear()
        if self._redis:
            self._redis.clear()
    
    @property
    def stats(self) -> Dict[str, Any]:
        return {'local': self._local.stats}


def cached(ttl: int = 3600, key_prefix: str = ''):
    """Decorator for caching function results."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            if hasattr(self, '_cache') and self._cache:
                # Build cache key
                key = f"{key_prefix}:{func.__name__}:{hash(str(args))}:{hash(str(sorted(kwargs.items())))}"
                
                # Check cache
                result = self._cache.get(key)
                if result is not None:
                    return result
                
                # Compute and cache
                result = func(self, *args, **kwargs)
                self._cache.set(key, result, ttl)
                return result
            
            return func(self, *args, **kwargs)
        return wrapper
    return decorator


# =============================================================================
# PERFORMANCE: PARALLEL PROCESSING
# =============================================================================

class ParallelProcessor:
    """Manages parallel processing for CPU and I/O bound tasks."""
    
    def __init__(self, thread_workers: int = 8, process_workers: int = 4):
        self._thread_pool = ThreadPoolExecutor(max_workers=thread_workers)
        self._process_pool = ProcessPoolExecutor(max_workers=process_workers)
        self._async_loop = None
        self._async_thread = None
    
    def map_threads(self, func: Callable, items: List[Any]) -> List[Any]:
        """Parallel map using threads (good for I/O bound tasks)."""
        futures = [self._thread_pool.submit(func, item) for item in items]
        return [f.result() for f in as_completed(futures)]
    
    def map_processes(self, func: Callable, items: List[Any]) -> List[Any]:
        """Parallel map using processes (good for CPU bound tasks)."""
        futures = [self._process_pool.submit(func, item) for item in items]
        return [f.result() for f in as_completed(futures)]
    
    def submit_thread(self, func: Callable, *args, **kwargs):
        """Submit task to thread pool."""
        return self._thread_pool.submit(func, *args, **kwargs)
    
    def submit_process(self, func: Callable, *args, **kwargs):
        """Submit task to process pool."""
        return self._process_pool.submit(func, *args, **kwargs)
    
    def shutdown(self):
        """Cleanup pools."""
        self._thread_pool.shutdown(wait=False)
        self._process_pool.shutdown(wait=False)


class AsyncProcessor:
    """Async processing for high-concurrency scenarios."""
    
    def __init__(self):
        self._loop = None
        self._thread = None
    
    def _get_loop(self) -> asyncio.AbstractEventLoop:
        if self._loop is None or not self._loop.is_running():
            self._loop = asyncio.new_event_loop()
            self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
            self._thread.start()
        return self._loop
    
    def run_async(self, coro):
        """Run coroutine in background event loop."""
        loop = self._get_loop()
        return asyncio.run_coroutine_threadsafe(coro, loop)
    
    async def gather(self, *coros):
        """Gather multiple coroutines."""
        return await asyncio.gather(*coros)


# =============================================================================
# PLUGIN SYSTEM
# =============================================================================

@dataclass
class PluginMetadata:
    """Metadata for a plugin."""
    name: str
    version: str
    author: str
    description: str
    dependencies: List[str] = field(default_factory=list)
    hooks: List[str] = field(default_factory=list)


class PluginHook(Enum):
    """Available plugin hooks."""
    BEFORE_ANALYZE = "before_analyze"      # Before thought analysis
    AFTER_ANALYZE = "after_analyze"        # After thought analysis
    QUESTION_GENERATE = "question_generate" # Custom question generation
    INSIGHT_GENERATE = "insight_generate"   # Custom insight generation
    STATE_DETECT = "state_detect"          # Custom state detection
    VALUE_EXTRACT = "value_extract"        # Custom value extraction
    FUTURE_SIMULATE = "future_simulate"    # Custom future simulation
    VISUALIZATION = "visualization"        # Custom visualization
    EXPORT = "export"                      # Custom export formats


class ThinkMatePlugin(ABC):
    """Base class for ThinkMate plugins."""
    
    @property
    @abstractmethod
    def metadata(self) -> PluginMetadata:
        """Return plugin metadata."""
        pass
    
    def on_load(self, thinkmate: 'ThinkMateV2') -> None:
        """Called when plugin is loaded."""
        pass
    
    def on_unload(self) -> None:
        """Called when plugin is unloaded."""
        pass


class PluginManager:
    """Manages plugin loading, unloading, and execution."""
    
    def __init__(self, plugin_dir: str = None):
        self._plugins: Dict[str, ThinkMatePlugin] = {}
        self._hooks: Dict[PluginHook, List[Callable]] = {hook: [] for hook in PluginHook}
        self._plugin_dir = Path(plugin_dir) if plugin_dir else Path.home() / '.thinkmate' / 'plugins'
        self._plugin_dir.mkdir(parents=True, exist_ok=True)
        self._watchers: List[Callable] = []
    
    def load_plugin(self, plugin_path: str) -> bool:
        """Load a plugin from file."""
        try:
            path = Path(plugin_path)
            spec = importlib.util.spec_from_file_location(path.stem, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[path.stem] = module
            spec.loader.exec_module(module)
            
            # Find plugin class
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if (isinstance(attr, type) and 
                    issubclass(attr, ThinkMatePlugin) and 
                    attr is not ThinkMatePlugin):
                    
                    plugin = attr()
                    self._plugins[plugin.metadata.name] = plugin
                    self._register_hooks(plugin)
                    
                    # Notify watchers
                    for watcher in self._watchers:
                        watcher('loaded', plugin.metadata.name)
                    
                    return True
            
            return False
        except Exception as e:
            print(f"Failed to load plugin {plugin_path}: {e}")
            return False
    
    def unload_plugin(self, name: str) -> bool:
        """Unload a plugin."""
        if name in self._plugins:
            plugin = self._plugins[name]
            plugin.on_unload()
            self._unregister_hooks(plugin)
            del self._plugins[name]
            
            for watcher in self._watchers:
                watcher('unloaded', name)
            
            return True
        return False
    
    def _register_hooks(self, plugin: ThinkMatePlugin) -> None:
        """Register plugin hooks."""
        for hook_name in plugin.metadata.hooks:
            try:
                hook = PluginHook(hook_name)
                handler = getattr(plugin, f'handle_{hook_name}', None)
                if handler:
                    self._hooks[hook].append(handler)
            except ValueError:
                pass
    
    def _unregister_hooks(self, plugin: ThinkMatePlugin) -> None:
        """Unregister plugin hooks."""
        for hook_name in plugin.metadata.hooks:
            try:
                hook = PluginHook(hook_name)
                handler = getattr(plugin, f'handle_{hook_name}', None)
                if handler and handler in self._hooks[hook]:
                    self._hooks[hook].remove(handler)
            except ValueError:
                pass
    
    def execute_hook(self, hook: PluginHook, *args, **kwargs) -> List[Any]:
        """Execute all handlers for a hook."""
        results = []
        for handler in self._hooks[hook]:
            try:
                result = handler(*args, **kwargs)
                if result is not None:
                    results.append(result)
            except Exception as e:
                print(f"Plugin hook error: {e}")
        return results
    
    def discover_plugins(self) -> List[str]:
        """Discover plugins in plugin directory."""
        plugins = []
        for path in self._plugin_dir.glob('*.py'):
            plugins.append(str(path))
        return plugins
    
    def auto_load_plugins(self) -> int:
        """Auto-load all discovered plugins."""
        count = 0
        for plugin_path in self.discover_plugins():
            if self.load_plugin(plugin_path):
                count += 1
        return count
    
    def add_watcher(self, callback: Callable) -> None:
        """Add plugin lifecycle watcher."""
        self._watchers.append(callback)
    
    @property
    def loaded_plugins(self) -> Dict[str, PluginMetadata]:
        """Get loaded plugin metadata."""
        return {name: p.metadata for name, p in self._plugins.items()}


# =============================================================================
# VISUALIZATION SYSTEM
# =============================================================================

@dataclass
class VisualizationState:
    """Current state for visualization."""
    thinking_state: str
    confidence: float
    emotion_trajectory: List[float]
    theme_frequencies: Dict[str, int]
    values: Dict[str, float]
    options: List[str]
    insights: List[str]
    timestamp: datetime


class VisualizationEngine:
    """Generates visualization data for cognitive states."""
    
    def __init__(self):
        self._history: List[VisualizationState] = []
        self._subscribers: List[Callable] = []
        self._lock = threading.Lock()
    
    def capture_state(self, session: 'ThinkingSession', detector: 'PatternDetector') -> VisualizationState:
        """Capture current state for visualization."""
        state = VisualizationState(
            thinking_state=session.state.value if session else 'idle',
            confidence=session.thoughts[-1].confidence_level if session and session.thoughts else 0.5,
            emotion_trajectory=detector.emotion_trajectory.copy() if detector else [],
            theme_frequencies=detector.theme_frequency.copy() if detector else {},
            values={k: v.importance for k, v in session.values_identified.items()} if session else {},
            options=list(session.options.keys()) if session else [],
            insights=session.insights if session else [],
            timestamp=datetime.now()
        )
        
        with self._lock:
            self._history.append(state)
            # Keep last 1000 states
            if len(self._history) > 1000:
                self._history = self._history[-1000:]
        
        # Notify subscribers
        for callback in self._subscribers:
            try:
                callback(state)
            except Exception:
                pass
        
        return state
    
    def subscribe(self, callback: Callable) -> None:
        """Subscribe to state updates."""
        self._subscribers.append(callback)
    
    def unsubscribe(self, callback: Callable) -> None:
        """Unsubscribe from state updates."""
        if callback in self._subscribers:
            self._subscribers.remove(callback)
    
    def get_history(self, limit: int = 100) -> List[VisualizationState]:
        """Get visualization history."""
        with self._lock:
            return self._history[-limit:]
    
    def generate_chart_data(self) -> Dict[str, Any]:
        """Generate data for charts."""
        history = self.get_history(50)
        
        return {
            'timeline': {
                'timestamps': [s.timestamp.isoformat() for s in history],
                'confidence': [s.confidence for s in history],
                'emotions': [sum(s.emotion_trajectory[-3:]) / 3 if s.emotion_trajectory else 0 for s in history]
            },
            'themes': history[-1].theme_frequencies if history else {},
            'values': history[-1].values if history else {},
            'current_state': history[-1].thinking_state if history else 'idle'
        }
    
    def generate_svg_state(self, state: VisualizationState) -> str:
        """Generate SVG visualization of current state."""
        
        # State colors
        state_colors = {
            'exploring': '#6366f1',
            'analyzing': '#8b5cf6',
            'stuck': '#ef4444',
            'avoiding': '#f59e0b',
            'emotional': '#ec4899',
            'clarifying': '#10b981',
            'ready': '#22c55e',
            'decided': '#06b6d4',
            'idle': '#6b7280'
        }
        
        color = state_colors.get(state.thinking_state, '#6b7280')
        
        # Generate emotion sparkline
        emotions = state.emotion_trajectory[-20:] if state.emotion_trajectory else [0]
        max_e = max(abs(min(emotions, default=0)), abs(max(emotions, default=0)), 1)
        normalized = [(e / max_e + 1) / 2 for e in emotions]  # 0-1 range
        
        points = ' '.join([f"{i * 10},{50 - n * 40}" for i, n in enumerate(normalized)])
        
        svg = f'''
        <svg viewBox="0 0 400 200" xmlns="http://www.w3.org/2000/svg">
            <!-- Background -->
            <rect width="400" height="200" fill="#0a0a0f" rx="8"/>
            
            <!-- State indicator -->
            <circle cx="30" cy="30" r="15" fill="{color}" opacity="0.8"/>
            <text x="55" y="35" fill="#e0e0e8" font-size="14" font-family="sans-serif">
                {state.thinking_state.upper()}
            </text>
            
            <!-- Confidence meter -->
            <rect x="200" y="20" width="180" height="20" fill="#1a1a25" rx="4"/>
            <rect x="200" y="20" width="{state.confidence * 180}" height="20" fill="{color}" rx="4"/>
            <text x="200" y="55" fill="#888" font-size="10" font-family="sans-serif">
                Confidence: {state.confidence:.0%}
            </text>
            
            <!-- Emotion trajectory -->
            <text x="20" y="90" fill="#888" font-size="10" font-family="sans-serif">Emotional Flow</text>
            <polyline points="{points}" fill="none" stroke="{color}" stroke-width="2" transform="translate(20, 60)"/>
            <line x1="20" y1="110" x2="220" y2="110" stroke="#333" stroke-width="1"/>
            
            <!-- Theme bubbles -->
            <text x="250" y="90" fill="#888" font-size="10" font-family="sans-serif">Themes</text>
        '''
        
        # Add theme bubbles
        themes = list(state.theme_frequencies.items())[:4]
        for i, (theme, count) in enumerate(themes):
            size = min(20, 8 + count * 2)
            svg += f'''
            <circle cx="{280 + (i % 2) * 50}" cy="{110 + (i // 2) * 35}" r="{size}" fill="{color}" opacity="0.6"/>
            <text x="{280 + (i % 2) * 50}" y="{115 + (i // 2) * 35}" fill="#fff" font-size="8" text-anchor="middle" font-family="sans-serif">
                {theme[:6]}
            </text>
            '''
        
        svg += '</svg>'
        return svg


# =============================================================================
# CLOUD DEPLOYMENT
# =============================================================================

class CloudConfig:
    """Configuration for cloud deployment."""
    
    def __init__(
        self,
        redis_url: str = None,
        websocket_enabled: bool = True,
        max_sessions_per_node: int = 1000,
        session_timeout: int = 3600,
        enable_clustering: bool = False,
        node_id: str = None
    ):
        self.redis_url = redis_url
        self.websocket_enabled = websocket_enabled
        self.max_sessions_per_node = max_sessions_per_node
        self.session_timeout = session_timeout
        self.enable_clustering = enable_clustering
        self.node_id = node_id or hashlib.md5(str(time.time()).encode()).hexdigest()[:8]


class DistributedSessionManager:
    """Manages sessions across distributed nodes."""
    
    def __init__(self, config: CloudConfig):
        self._config = config
        self._local_sessions: Dict[str, Any] = {}
        self._redis_client = None
        self._lock = threading.Lock()
        
        if config.redis_url:
            try:
                import redis
                self._redis_client = redis.from_url(config.redis_url)
            except ImportError:
                print("Warning: redis package not installed")
    
    def create_session(self, session_id: str, session_data: Any) -> bool:
        """Create a new session."""
        with self._lock:
            if len(self._local_sessions) >= self._config.max_sessions_per_node:
                self._evict_oldest_session()
            
            self._local_sessions[session_id] = {
                'data': session_data,
                'node': self._config.node_id,
                'created': time.time(),
                'accessed': time.time()
            }
            
            # Store in Redis for discovery
            if self._redis_client:
                self._redis_client.hset(
                    f'thinkmate:sessions:{session_id}',
                    mapping={
                        'node': self._config.node_id,
                        'created': str(time.time())
                    }
                )
                self._redis_client.expire(
                    f'thinkmate:sessions:{session_id}',
                    self._config.session_timeout
                )
            
            return True
    
    def get_session(self, session_id: str) -> Optional[Any]:
        """Get session data."""
        with self._lock:
            if session_id in self._local_sessions:
                self._local_sessions[session_id]['accessed'] = time.time()
                return self._local_sessions[session_id]['data']
            
            # Check Redis for session location
            if self._redis_client:
                session_info = self._redis_client.hgetall(f'thinkmate:sessions:{session_id}')
                if session_info and session_info.get(b'node', b'').decode() != self._config.node_id:
                    # Session on another node - would need inter-node communication
                    return None
            
            return None
    
    def update_session(self, session_id: str, session_data: Any) -> bool:
        """Update session data."""
        with self._lock:
            if session_id in self._local_sessions:
                self._local_sessions[session_id]['data'] = session_data
                self._local_sessions[session_id]['accessed'] = time.time()
                return True
            return False
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a session."""
        with self._lock:
            if session_id in self._local_sessions:
                del self._local_sessions[session_id]
                
                if self._redis_client:
                    self._redis_client.delete(f'thinkmate:sessions:{session_id}')
                
                return True
            return False
    
    def _evict_oldest_session(self) -> None:
        """Evict oldest session to make room."""
        if not self._local_sessions:
            return
        
        oldest_id = min(
            self._local_sessions.keys(),
            key=lambda k: self._local_sessions[k]['accessed']
        )
        del self._local_sessions[oldest_id]
        
        if self._redis_client:
            self._redis_client.delete(f'thinkmate:sessions:{oldest_id}')
    
    @property
    def stats(self) -> Dict[str, Any]:
        """Get session manager stats."""
        return {
            'node_id': self._config.node_id,
            'local_sessions': len(self._local_sessions),
            'max_sessions': self._config.max_sessions_per_node,
            'redis_connected': self._redis_client is not None
        }


class WebSocketHub:
    """WebSocket hub for real-time updates."""
    
    def __init__(self):
        self._connections: Dict[str, Set[Any]] = {}  # session_id -> connections
        self._lock = threading.Lock()
    
    def register(self, session_id: str, connection: Any) -> None:
        """Register a WebSocket connection."""
        with self._lock:
            if session_id not in self._connections:
                self._connections[session_id] = set()
            self._connections[session_id].add(connection)
    
    def unregister(self, session_id: str, connection: Any) -> None:
        """Unregister a WebSocket connection."""
        with self._lock:
            if session_id in self._connections:
                self._connections[session_id].discard(connection)
                if not self._connections[session_id]:
                    del self._connections[session_id]
    
    async def broadcast(self, session_id: str, message: Dict[str, Any]) -> None:
        """Broadcast message to all connections for a session."""
        with self._lock:
            connections = self._connections.get(session_id, set()).copy()
        
        for conn in connections:
            try:
                if hasattr(conn, 'send_json'):
                    await conn.send_json(message)
                elif hasattr(conn, 'send'):
                    await conn.send(json.dumps(message))
            except Exception:
                # Connection closed
                self.unregister(session_id, conn)
    
    def broadcast_sync(self, session_id: str, message: Dict[str, Any]) -> None:
        """Synchronous broadcast (creates event loop if needed)."""
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        if loop.is_running():
            asyncio.ensure_future(self.broadcast(session_id, message))
        else:
            loop.run_until_complete(self.broadcast(session_id, message))


# =============================================================================
# CORE DATA STRUCTURES (from v1, optimized)
# =============================================================================

class ThinkingState(Enum):
    EXPLORING = "exploring"
    ANALYZING = "analyzing"
    STUCK = "stuck"
    AVOIDING = "avoiding"
    EMOTIONAL = "emotional"
    CLARIFYING = "clarifying"
    READY = "ready"
    DECIDED = "decided"


class QuestionType(Enum):
    CLARIFYING = "clarifying"
    DEEPENING = "deepening"
    CHALLENGING = "challenging"
    VALUES = "values"
    FEAR = "fear"
    FUTURE = "future"
    PAST = "past"
    PRACTICAL = "practical"
    PERMISSION = "permission"


@dataclass
class ThoughtFragment:
    content: str
    timestamp: datetime
    emotions_detected: List[str] = field(default_factory=list)
    themes: List[str] = field(default_factory=list)
    is_question: bool = False
    is_about_self: bool = False
    is_about_others: bool = False
    mentions_fear: bool = False
    mentions_desire: bool = False
    confidence_level: float = 0.5


@dataclass
class Value:
    name: str
    importance: float
    times_mentioned: int
    first_mentioned: datetime
    last_mentioned: datetime
    context_quotes: List[str] = field(default_factory=list)


@dataclass
class DecisionOption:
    name: str
    pros: List[str] = field(default_factory=list)
    cons: List[str] = field(default_factory=list)
    fears: List[str] = field(default_factory=list)
    hopes: List[str] = field(default_factory=list)
    practical_steps: List[str] = field(default_factory=list)
    emotional_weight: float = 0.5


@dataclass 
class ThinkingSession:
    session_id: str
    started: datetime
    decision_topic: str
    thoughts: List[ThoughtFragment] = field(default_factory=list)
    values_identified: Dict[str, Value] = field(default_factory=dict)
    options: Dict[str, DecisionOption] = field(default_factory=dict)
    state: ThinkingState = ThinkingState.EXPLORING
    insights: List[str] = field(default_factory=list)
    questions_asked: List[Tuple[QuestionType, str]] = field(default_factory=list)


# =============================================================================
# OPTIMIZED PATTERN DETECTOR
# =============================================================================

class PatternDetector:
    """Optimized pattern detector with caching and parallel processing."""
    
    # Precompiled patterns for performance
    FEAR_WORDS = frozenset({
        'afraid', 'scared', 'worried', 'anxious', 'nervous', 'terrified',
        'dread', 'panic', 'fear', 'scary', 'frightening', 'concerning',
        'what if', 'might fail', 'could go wrong', 'risk', 'dangerous'
    })
    
    DESIRE_WORDS = frozenset({
        'want', 'wish', 'hope', 'dream', 'love to', 'would be great',
        'excited', 'passion', 'desire', 'aspire', 'goal', 'ideal',
        'perfect', 'amazing', 'wonderful', 'fantastic'
    })
    
    UNCERTAINTY_WORDS = frozenset({
        'maybe', 'perhaps', 'might', 'could', 'possibly', 'not sure',
        "don't know", 'uncertain', 'confused', 'unclear', 'hard to say',
        'on one hand', 'on the other', 'torn', 'conflicted'
    })
    
    AVOIDANCE_PATTERNS = frozenset({
        'anyway', 'whatever', "doesn't matter", 'not important',
        'forget it', 'never mind', "let's move on", 'changing topic',
        "that's not the issue", 'beside the point'
    })
    
    STUCK_PATTERNS = frozenset({
        'but then again', 'going in circles', 'back to', 'same thing',
        'already said', 'keep coming back', "can't decide", 'stuck',
        'paralyzed', 'frozen', 'overwhelmed'
    })
    
    VALUE_INDICATORS = frozenset({
        'important', 'matters', 'care about', 'value', 'priority',
        'principle', 'believe', 'stand for', 'non-negotiable',
        'fundamental', 'core', 'essential', 'must have'
    })
    
    POSITIVE_EMOTIONS = frozenset({
        'happy', 'excited', 'hopeful', 'grateful', 'proud', 'confident',
        'peaceful', 'relieved', 'inspired', 'motivated', 'energized'
    })
    
    NEGATIVE_EMOTIONS = frozenset({
        'sad', 'angry', 'frustrated', 'disappointed', 'hurt', 'lonely',
        'exhausted', 'overwhelmed', 'guilty', 'ashamed', 'resentful'
    })
    
    # Theme detection patterns (precompiled)
    THEME_PATTERNS = {
        'work': re.compile(r'\b(work|job|career|boss|colleague|office|meeting)\b', re.I),
        'relationships': re.compile(r'\b(family|parent|child|spouse|partner|friend|love)\b', re.I),
        'finances': re.compile(r'\b(money|salary|afford|cost|financial|budget|debt)\b', re.I),
        'health': re.compile(r'\b(health|tired|sick|energy|stress|sleep|exercise)\b', re.I),
        'meaning': re.compile(r'\b(meaning|purpose|fulfillment|happy|life|soul)\b', re.I),
        'time': re.compile(r'\b(time|busy|schedule|balance|hours|days)\b', re.I),
        'location': re.compile(r'\b(move|location|city|country|home|relocate)\b', re.I),
        'growth': re.compile(r'\b(learn|grow|skill|education|develop|improve)\b', re.I),
    }
    
    def __init__(self, cache: CacheBackend = None, parallel: ParallelProcessor = None):
        self.thought_history: List[ThoughtFragment] = []
        self.theme_frequency: Dict[str, int] = {}
        self.emotion_trajectory: List[float] = []
        self._cache = cache or LocalCache(max_size=1000)
        self._parallel = parallel
    
    @cached(ttl=60, key_prefix='analyze')
    def analyze_thought(self, text: str) -> ThoughtFragment:
        """Analyze a single thought with caching."""
        text_lower = text.lower()
        
        # Parallel emotion and theme detection
        emotions = self._detect_emotions(text_lower)
        themes = self._detect_themes(text_lower)
        
        for theme in themes:
            self.theme_frequency[theme] = self.theme_frequency.get(theme, 0) + 1
        
        fragment = ThoughtFragment(
            content=text,
            timestamp=datetime.now(),
            emotions_detected=emotions,
            themes=themes,
            is_question='?' in text,
            is_about_self=bool(re.search(r'\bi\s|\bme\s|\bmy\s|i\'m|i\'ve', text_lower)),
            is_about_others=bool(re.search(r'\bthey\b|\bthem\b|\bhe\s|\bshe\s|\bpeople\b', text_lower)),
            mentions_fear=any(w in text_lower for w in self.FEAR_WORDS),
            mentions_desire=any(w in text_lower for w in self.DESIRE_WORDS),
            confidence_level=self._assess_confidence(text_lower)
        )
        
        self.thought_history.append(fragment)
        emotion_score = len([e for e in emotions if e.startswith('+')]) - len([e for e in emotions if e.startswith('-')])
        self.emotion_trajectory.append(emotion_score)
        
        return fragment
    
    def _detect_emotions(self, text: str) -> List[str]:
        """Detect emotions in text."""
        emotions = []
        for word in self.POSITIVE_EMOTIONS:
            if word in text:
                emotions.append(f"+{word}")
        for word in self.NEGATIVE_EMOTIONS:
            if word in text:
                emotions.append(f"-{word}")
        return emotions
    
    def _detect_themes(self, text: str) -> List[str]:
        """Detect themes using precompiled patterns."""
        themes = []
        for theme, pattern in self.THEME_PATTERNS.items():
            if pattern.search(text):
                themes.append(theme)
        return themes
    
    def _assess_confidence(self, text: str) -> float:
        """Assess confidence level."""
        confidence = 0.5
        
        uncertainty_count = sum(1 for w in self.UNCERTAINTY_WORDS if w in text)
        confidence -= uncertainty_count * 0.1
        
        if any(w in text for w in ['definitely', 'absolutely', 'certain', 'sure', 'know']):
            confidence += 0.2
        
        if '?' in text:
            confidence -= 0.1
        
        return max(0.0, min(1.0, confidence))
    
    def detect_thinking_state(self, recent_thoughts: List[ThoughtFragment]) -> ThinkingState:
        """Detect current thinking state."""
        if len(recent_thoughts) < 2:
            return ThinkingState.EXPLORING
        
        recent_text = ' '.join(t.content.lower() for t in recent_thoughts[-5:])
        
        if any(p in recent_text for p in self.STUCK_PATTERNS):
            return ThinkingState.STUCK
        
        if any(p in recent_text for p in self.AVOIDANCE_PATTERNS):
            return ThinkingState.AVOIDING
        
        recent_emotions = []
        for t in recent_thoughts[-5:]:
            recent_emotions.extend(t.emotions_detected)
        if len(recent_emotions) > 5:
            return ThinkingState.EMOTIONAL
        
        if len(recent_thoughts) >= 3:
            confidence_trend = [t.confidence_level for t in recent_thoughts[-3:]]
            if all(confidence_trend[i] <= confidence_trend[i+1] for i in range(len(confidence_trend)-1)):
                if confidence_trend[-1] > 0.7:
                    return ThinkingState.READY
                return ThinkingState.CLARIFYING
        
        return ThinkingState.ANALYZING
    
    def identify_values(self, thoughts: List[ThoughtFragment]) -> Dict[str, Value]:
        """Extract values from thoughts."""
        values = {}
        
        value_patterns = [
            (r'(\w+) (?:is|are) (?:really |very |most )?important', 1),
            (r'i (?:really |deeply )?(?:care|value) (?:about )?(\w+)', 1),
            (r"(?:can't|won't) compromise on (\w+)", 1),
            (r'(\w+) matters (?:most|a lot)', 1),
            (r'my (\w+) comes first', 1),
        ]
        
        for thought in thoughts:
            text_lower = thought.content.lower()
            
            if any(v in text_lower for v in self.VALUE_INDICATORS):
                for pattern, group in value_patterns:
                    matches = re.findall(pattern, text_lower)
                    for match in matches:
                        value_name = match.strip()
                        if len(value_name) > 2:
                            if value_name not in values:
                                values[value_name] = Value(
                                    name=value_name,
                                    importance=0.5,
                                    times_mentioned=0,
                                    first_mentioned=thought.timestamp,
                                    last_mentioned=thought.timestamp,
                                    context_quotes=[]
                                )
                            values[value_name].times_mentioned += 1
                            values[value_name].last_mentioned = thought.timestamp
                            values[value_name].importance = min(1.0, values[value_name].importance + 0.1)
                            if len(values[value_name].context_quotes) < 3:
                                values[value_name].context_quotes.append(thought.content[:100])
        
        return values
    
    def get_dominant_themes(self, top_n: int = 3) -> List[Tuple[str, int]]:
        """Get most frequent themes."""
        sorted_themes = sorted(self.theme_frequency.items(), key=lambda x: x[1], reverse=True)
        return sorted_themes[:top_n]
    
    def get_emotional_trend(self) -> str:
        """Describe emotional trajectory."""
        if len(self.emotion_trajectory) < 3:
            return "not enough data"
        
        recent = self.emotion_trajectory[-5:]
        avg = sum(recent) / len(recent)
        
        if avg > 0.5:
            return "increasingly positive"
        elif avg < -0.5:
            return "increasingly negative"
        elif all(recent[i] <= recent[i+1] for i in range(len(recent)-1)):
            return "improving"
        elif all(recent[i] >= recent[i+1] for i in range(len(recent)-1)):
            return "declining"
        else:
            return "fluctuating"


# =============================================================================
# QUESTION GENERATOR (unchanged logic, added plugin hooks)
# =============================================================================

class QuestionGenerator:
    """Question generator with plugin support."""
    
    def __init__(self, plugin_manager: PluginManager = None):
        self.questions_asked = []
        self._plugin_manager = plugin_manager
    
    def generate_question(
        self,
        state: ThinkingState,
        recent_thought: ThoughtFragment,
        values: Dict[str, Value],
        options: Dict[str, DecisionOption],
        fear_count: int,
        desire_count: int
    ) -> Tuple[QuestionType, str]:
        """Generate appropriate question."""
        
        # Check plugins first
        if self._plugin_manager:
            plugin_questions = self._plugin_manager.execute_hook(
                PluginHook.QUESTION_GENERATE,
                state=state,
                thought=recent_thought,
                values=values,
                options=options
            )
            if plugin_questions:
                return plugin_questions[0]
        
        # Default question generation
        if state == ThinkingState.STUCK:
            return self._unstick_question(recent_thought, values)
        elif state == ThinkingState.AVOIDING:
            return self._confront_avoidance(recent_thought)
        elif state == ThinkingState.EMOTIONAL:
            return self._ground_emotion(recent_thought)
        elif state == ThinkingState.EXPLORING:
            return self._explore_deeper(recent_thought, values, options)
        elif state == ThinkingState.ANALYZING:
            return self._sharpen_analysis(recent_thought, options, fear_count, desire_count)
        elif state == ThinkingState.CLARIFYING:
            return self._confirm_clarity(recent_thought, values)
        elif state == ThinkingState.READY:
            return self._prepare_action(recent_thought, options)
        else:
            return self._default_question(recent_thought)
    
    def _unstick_question(self, thought: ThoughtFragment, values: Dict[str, Value]) -> Tuple[QuestionType, str]:
        questions = [
            (QuestionType.CHALLENGING, "You've been circling this for a while. What would happen if you just made a choice right now, even a temporary one?"),
            (QuestionType.VALUES, "Setting aside the practical concerns for a moment - what does your gut say?"),
            (QuestionType.FEAR, "What's the worst that could realistically happen? Not the catastrophe, the realistic worst."),
            (QuestionType.PERMISSION, "What if there's no perfect answer, and that's okay?"),
            (QuestionType.PAST, "When you've been stuck like this before, what eventually helped you move forward?"),
        ]
        
        for q_type, q_text in questions:
            if q_text not in [q[1] for q in self.questions_asked[-5:]]:
                self.questions_asked.append((q_type, q_text))
                return (q_type, q_text)
        
        return questions[0]
    
    def _confront_avoidance(self, thought: ThoughtFragment) -> Tuple[QuestionType, str]:
        questions = [
            (QuestionType.DEEPENING, "I noticed you changed direction there. What were we getting close to?"),
            (QuestionType.FEAR, "It seems like there's something here that's hard to look at directly. What might that be?"),
            (QuestionType.PERMISSION, "What if it's safe to explore that thought you just stepped away from?"),
            (QuestionType.CLARIFYING, "What made you want to move on from that topic?"),
        ]
        
        for q_type, q_text in questions:
            if q_text not in [q[1] for q in self.questions_asked[-3:]]:
                self.questions_asked.append((q_type, q_text))
                return (q_type, q_text)
        
        return questions[0]
    
    def _ground_emotion(self, thought: ThoughtFragment) -> Tuple[QuestionType, str]:
        emotions = thought.emotions_detected
        
        if any('fear' in e or 'anxious' in e or 'worried' in e for e in emotions):
            return (QuestionType.FEAR, "There's a lot of fear here. If you could name specifically what you're afraid of, what would it be?")
        
        if any('angry' in e or 'frustrated' in e for e in emotions):
            return (QuestionType.DEEPENING, "I hear frustration. What's underneath that? What need isn't being met?")
        
        if any('sad' in e or 'hurt' in e for e in emotions):
            return (QuestionType.DEEPENING, "What are you grieving in this situation? What might you be losing?")
        
        return (QuestionType.CLARIFYING, "There's a lot of feeling here. Can you separate what you're feeling from what you're thinking for a moment?")
    
    def _explore_deeper(self, thought: ThoughtFragment, values: Dict[str, Value], options: Dict[str, DecisionOption]) -> Tuple[QuestionType, str]:
        if not options:
            return (QuestionType.CLARIFYING, "What options are you considering? Even if they seem unrealistic.")
        
        if not values:
            return (QuestionType.VALUES, "What matters most to you in this decision? Not what should matter - what actually does?")
        
        if thought.mentions_fear and not thought.mentions_desire:
            return (QuestionType.FUTURE, "You've talked about what you're afraid of. What are you hoping for?")
        
        if thought.mentions_desire and not thought.mentions_fear:
            return (QuestionType.FEAR, "You've talked about what you want. What concerns you about going after it?")
        
        return (QuestionType.DEEPENING, "Tell me more about that. Why does it matter to you?")
    
    def _sharpen_analysis(self, thought: ThoughtFragment, options: Dict[str, DecisionOption], fear_count: int, desire_count: int) -> Tuple[QuestionType, str]:
        if fear_count > desire_count * 2:
            return (QuestionType.CHALLENGING, "You've mentioned a lot of fears. Are you making this decision from fear or toward something you want?")
        
        if len(options) == 2:
            opt_names = list(options.keys())
            return (QuestionType.FUTURE, f"Imagine it's one year from now and you chose {opt_names[0]}. What does your life look like? Now imagine you chose {opt_names[1]}. What's different?")
        
        if thought.confidence_level < 0.4:
            return (QuestionType.VALUES, "What would need to be true for you to feel confident about a choice?")
        
        return (QuestionType.PRACTICAL, "If you had to decide today, what would you choose? And what's stopping you from choosing that?")
    
    def _confirm_clarity(self, thought: ThoughtFragment, values: Dict[str, Value]) -> Tuple[QuestionType, str]:
        if values:
            top_value = max(values.values(), key=lambda v: v.importance)
            return (QuestionType.VALUES, f"It sounds like {top_value.name} is really central to this. Does your emerging choice honor that?")
        
        return (QuestionType.CLARIFYING, "You seem to be getting clearer. What's becoming more obvious?")
    
    def _prepare_action(self, thought: ThoughtFragment, options: Dict[str, DecisionOption]) -> Tuple[QuestionType, str]:
        questions = [
            (QuestionType.PRACTICAL, "What's the very first step you would need to take?"),
            (QuestionType.PRACTICAL, "Who do you need to tell about this decision?"),
            (QuestionType.FUTURE, "What will you do when the doubt creeps back in?"),
            (QuestionType.CHALLENGING, "Is there anything that could change your mind at this point?"),
        ]
        
        for q_type, q_text in questions:
            if q_text not in [q[1] for q in self.questions_asked[-5:]]:
                self.questions_asked.append((q_type, q_text))
                return (q_type, q_text)
        
        return (QuestionType.PERMISSION, "It's okay to decide. You have enough information.")
    
    def _default_question(self, thought: ThoughtFragment) -> Tuple[QuestionType, str]:
        if thought.is_question:
            return (QuestionType.CLARIFYING, "What do you think the answer might be?")
        return (QuestionType.DEEPENING, "Say more about that?")


# =============================================================================
# FUTURE SIMULATOR
# =============================================================================

class FutureSimulator:
    """Simulates possible futures with plugin support."""
    
    def __init__(self, plugin_manager: PluginManager = None):
        self._plugin_manager = plugin_manager
    
    def simulate_path(
        self,
        option: DecisionOption,
        values: Dict[str, Value],
        timeframe: str = "6 months"
    ) -> Dict[str, Any]:
        """Simulate choosing an option."""
        
        # Check plugins
        if self._plugin_manager:
            plugin_results = self._plugin_manager.execute_hook(
                PluginHook.FUTURE_SIMULATE,
                option=option,
                values=values,
                timeframe=timeframe
            )
            if plugin_results:
                return plugin_results[0]
        
        simulation = {
            'option': option.name,
            'timeframe': timeframe,
            'likely_positives': [],
            'likely_challenges': [],
            'values_alignment': {},
            'questions_youll_face': [],
            'what_youll_need': [],
        }
        
        for pro in option.pros:
            simulation['likely_positives'].append(f"You'll likely experience: {pro}")
        
        for con in option.cons:
            simulation['likely_challenges'].append(f"You'll need to navigate: {con}")
        
        for value_name, value in values.items():
            option_text = ' '.join(option.pros + option.cons + option.hopes + option.fears).lower()
            if value_name.lower() in option_text:
                in_pros = any(value_name.lower() in p.lower() for p in option.pros + option.hopes)
                in_cons = any(value_name.lower() in c.lower() for c in option.cons + option.fears)
                
                if in_pros and not in_cons:
                    simulation['values_alignment'][value_name] = "supported"
                elif in_cons and not in_pros:
                    simulation['values_alignment'][value_name] = "challenged"
                elif in_pros and in_cons:
                    simulation['values_alignment'][value_name] = "tension"
        
        if option.fears:
            simulation['questions_youll_face'].append(f"How will you handle it if {option.fears[0].lower()}?")
        
        if option.hopes:
            simulation['questions_youll_face'].append(f"What will you do to make '{option.hopes[0].lower()}' more likely?")
        
        if option.cons:
            simulation['what_youll_need'].append("Support for the hard parts")
        if option.practical_steps:
            simulation['what_youll_need'].append("A concrete plan for first steps")
        
        simulation['what_youll_need'].append("Self-compassion when doubt returns")
        simulation['what_youll_need'].append("Someone to celebrate with or lean on")
        
        return simulation


# =============================================================================
# INSIGHT GENERATOR
# =============================================================================

class InsightGenerator:
    """Generates insights with plugin support."""
    
    def __init__(self, plugin_manager: PluginManager = None):
        self._plugin_manager = plugin_manager
    
    def generate_insights(
        self,
        thoughts: List[ThoughtFragment],
        values: Dict[str, Value],
        options: Dict[str, DecisionOption],
        detector: PatternDetector
    ) -> List[str]:
        """Generate insights."""
        insights = []
        
        # Check plugins first
        if self._plugin_manager:
            plugin_insights = self._plugin_manager.execute_hook(
                PluginHook.INSIGHT_GENERATE,
                thoughts=thoughts,
                values=values,
                options=options
            )
            insights.extend(plugin_insights)
        
        # Default insights
        themes = detector.get_dominant_themes(3)
        if themes:
            theme_names = [t[0] for t in themes]
            if len(theme_names) == 1:
                insights.append(f"This decision seems to be primarily about {theme_names[0]}.")
            else:
                insights.append(f"This decision touches on {', '.join(theme_names[:-1])} and {theme_names[-1]}.")
        
        fear_count = sum(1 for t in thoughts if t.mentions_fear)
        desire_count = sum(1 for t in thoughts if t.mentions_desire)
        
        if fear_count > desire_count * 2:
            insights.append("You've talked a lot more about fears than desires. This decision might be driven more by avoiding something than moving toward something.")
        elif desire_count > fear_count * 2:
            insights.append("You're clear about what you want. The question might be whether you'll give yourself permission to go after it.")
        elif fear_count > 0 and desire_count > 0:
            insights.append("You're holding both fear and desire, which is healthy. Both are giving you information.")
        
        if values:
            top_values = sorted(values.values(), key=lambda v: v.importance, reverse=True)[:3]
            value_names = [v.name for v in top_values]
            insights.append(f"Your core values in this seem to be: {', '.join(value_names)}.")
        
        if len(thoughts) >= 5:
            early_confidence = sum(t.confidence_level for t in thoughts[:len(thoughts)//2]) / (len(thoughts)//2)
            late_confidence = sum(t.confidence_level for t in thoughts[len(thoughts)//2:]) / (len(thoughts) - len(thoughts)//2)
            
            if late_confidence > early_confidence + 0.2:
                insights.append("You're getting clearer as you talk through this.")
            elif early_confidence > late_confidence + 0.2:
                insights.append("You seemed more certain at the start. Something might be complicating your initial clarity.")
        
        trend = detector.get_emotional_trend()
        if trend == "improving":
            insights.append("Your emotional state seems to be improving as you think this through.")
        elif trend == "declining":
            insights.append("This seems to be getting heavier as you explore it. That's okay - sometimes we need to feel the weight before we can put it down.")
        
        return insights


# =============================================================================
# MAIN THINKMATE V2 CLASS
# =============================================================================

class ThinkMateV2:
    """
    ThinkMate v2.0 - Enhanced Cognitive Companion
    
    Features:
    - Performance: Caching, parallel processing
    - Visualization: Real-time cognitive state tracking
    - Plugins: Third-party module support
    - Cloud: Distributed session management, WebSocket
    """
    
    def __init__(
        self,
        storage_path: Optional[str] = None,
        cache: CacheBackend = None,
        cloud_config: CloudConfig = None,
        plugin_dir: str = None
    ):
        """Initialize ThinkMate v2."""
        self.storage_path = storage_path or str(Path.home() / '.thinkmate')
        Path(self.storage_path).mkdir(exist_ok=True)
        
        # Performance
        self._cache = cache or HybridCache()
        self._parallel = ParallelProcessor()
        self._async = AsyncProcessor()
        
        # Cloud
        self._cloud_config = cloud_config
        self._session_manager = DistributedSessionManager(cloud_config) if cloud_config else None
        self._websocket_hub = WebSocketHub() if cloud_config and cloud_config.websocket_enabled else None
        
        # Plugins
        self._plugin_manager = PluginManager(plugin_dir)
        self._plugin_manager.auto_load_plugins()
        
        # Visualization
        self._viz = VisualizationEngine()
        
        # Core components with caching and plugins
        self.detector = PatternDetector(cache=self._cache, parallel=self._parallel)
        self.question_gen = QuestionGenerator(plugin_manager=self._plugin_manager)
        self.simulator = FutureSimulator(plugin_manager=self._plugin_manager)
        self.insight_gen = InsightGenerator(plugin_manager=self._plugin_manager)
        
        # Session
        self.session: Optional[ThinkingSession] = None
        self.db = self._init_database()
    
    def _init_database(self) -> sqlite3.Connection:
        """Initialize SQLite database."""
        db_path = Path(self.storage_path) / 'thinkmate.db'
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                started TEXT,
                decision_topic TEXT,
                state TEXT,
                data TEXT
            )
        ''')
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS user_values (
                id INTEGER PRIMARY KEY,
                name TEXT UNIQUE,
                importance REAL,
                times_seen INTEGER
            )
        ''')
        
        conn.commit()
        return conn
    
    def start_session(self, topic: str) -> str:
        """Start a new thinking session."""
        session_id = hashlib.md5(f"{topic}{time.time()}".encode()).hexdigest()[:12]
        
        self.session = ThinkingSession(
            session_id=session_id,
            started=datetime.now(),
            decision_topic=topic
        )
        
        # Reset detector
        self.detector = PatternDetector(cache=self._cache, parallel=self._parallel)
        self.question_gen = QuestionGenerator(plugin_manager=self._plugin_manager)
        
        # Cloud session
        if self._session_manager:
            self._session_manager.create_session(session_id, self.session)
        
        return f"Let's think through this together: {topic}\n\nTell me what's on your mind. There's no wrong place to start."
    
    def think(self, thought: str) -> None:
        """Process a new thought."""
        if not self.session:
            raise ValueError("No active session. Call start_session first.")
        
        # Execute before_analyze hooks
        self._plugin_manager.execute_hook(PluginHook.BEFORE_ANALYZE, thought=thought)
        
        # Analyze
        fragment = self.detector.analyze_thought(thought)
        self.session.thoughts.append(fragment)
        
        # Update state
        self.session.state = self.detector.detect_thinking_state(self.session.thoughts)
        
        # Extract values
        self.session.values_identified = self.detector.identify_values(self.session.thoughts)
        
        # Extract options
        self._extract_options(thought)
        
        # Execute after_analyze hooks
        self._plugin_manager.execute_hook(PluginHook.AFTER_ANALYZE, thought=thought, fragment=fragment)
        
        # Capture visualization state
        viz_state = self._viz.capture_state(self.session, self.detector)
        
        # WebSocket broadcast
        if self._websocket_hub:
            self._websocket_hub.broadcast_sync(self.session.session_id, {
                'type': 'state_update',
                'state': viz_state.thinking_state,
                'confidence': viz_state.confidence
            })
    
    def _extract_options(self, text: str) -> None:
        """Extract decision options from text."""
        text_lower = text.lower()
        
        vs_patterns = [
            r'(?:between|choosing|decide)\s+(.+?)\s+(?:or|vs|versus|and)\s+(.+?)(?:\.|$|,)',
            r'(?:stay|leave|take|quit|accept|reject)\s+(.+)',
        ]
        
        for pattern in vs_patterns:
            matches = re.findall(pattern, text_lower)
            for match in matches:
                if isinstance(match, tuple):
                    for opt in match:
                        opt_name = opt.strip()[:50]
                        if opt_name and opt_name not in self.session.options:
                            self.session.options[opt_name] = DecisionOption(name=opt_name)
                else:
                    opt_name = match.strip()[:50]
                    if opt_name and opt_name not in self.session.options:
                        self.session.options[opt_name] = DecisionOption(name=opt_name)
        
        for opt_name, option in self.session.options.items():
            if opt_name.lower() in text_lower:
                if any(w in text_lower for w in ['good', 'pro', 'benefit', 'advantage', 'like']):
                    if text not in option.pros:
                        option.pros.append(text[:100])
                if any(w in text_lower for w in ['bad', 'con', 'downside', 'disadvantage', 'worry']):
                    if text not in option.cons:
                        option.cons.append(text[:100])
                if any(w in text_lower for w in ['afraid', 'fear', 'worried', 'scared']):
                    if text not in option.fears:
                        option.fears.append(text[:100])
                if any(w in text_lower for w in ['hope', 'wish', 'want', 'dream', 'excited']):
                    if text not in option.hopes:
                        option.hopes.append(text[:100])
    
    def respond(self) -> str:
        """Generate ThinkMate's response."""
        if not self.session or not self.session.thoughts:
            return "Tell me what you're thinking about."
        
        recent = self.session.thoughts[-1]
        
        fear_count = sum(1 for t in self.session.thoughts if t.mentions_fear)
        desire_count = sum(1 for t in self.session.thoughts if t.mentions_desire)
        
        q_type, question = self.question_gen.generate_question(
            state=self.session.state,
            recent_thought=recent,
            values=self.session.values_identified,
            options=self.session.options,
            fear_count=fear_count,
            desire_count=desire_count
        )
        
        self.session.questions_asked.append((q_type, question))
        
        response_parts = []
        
        if len(self.session.thoughts) % 4 == 0 and len(self.session.thoughts) > 3:
            themes = self.detector.get_dominant_themes(2)
            if themes:
                theme_names = [t[0] for t in themes]
                response_parts.append(f"I'm hearing a lot about {' and '.join(theme_names)}.")
        
        if self.session.state == ThinkingState.STUCK:
            response_parts.append("It sounds like you might be going in circles a bit.")
        elif self.session.state == ThinkingState.EMOTIONAL:
            response_parts.append("There's a lot of feeling here, which is natural for big decisions.")
        elif self.session.state == ThinkingState.CLARIFYING:
            response_parts.append("You're getting clearer.")
        elif self.session.state == ThinkingState.READY:
            response_parts.append("It sounds like you might be close to knowing what you want to do.")
        
        response_parts.append(question)
        
        return " ".join(response_parts)
    
    def get_insights(self) -> List[str]:
        """Get current insights."""
        if not self.session:
            return []
        
        return self.insight_gen.generate_insights(
            self.session.thoughts,
            self.session.values_identified,
            self.session.options,
            self.detector
        )
    
    def simulate_future(self, option_name: str, timeframe: str = "6 months") -> Dict[str, Any]:
        """Simulate choosing an option."""
        if not self.session:
            return {}
        
        if option_name not in self.session.options:
            return {'error': f"Option '{option_name}' not found"}
        
        return self.simulator.simulate_path(
            self.session.options[option_name],
            self.session.values_identified,
            timeframe
        )
    
    def get_status(self) -> Dict[str, Any]:
        """Get session status."""
        if not self.session:
            return {'status': 'no active session'}
        
        return {
            'session_id': self.session.session_id,
            'topic': self.session.decision_topic,
            'state': self.session.state.value,
            'thoughts_processed': len(self.session.thoughts),
            'values_identified': list(self.session.values_identified.keys()),
            'options_identified': list(self.session.options.keys()),
            'questions_asked': len(self.session.questions_asked),
            'dominant_themes': self.detector.get_dominant_themes(3),
            'emotional_trend': self.detector.get_emotional_trend(),
        }
    
    def get_visualization(self) -> Dict[str, Any]:
        """Get visualization data."""
        return {
            'chart_data': self._viz.generate_chart_data(),
            'svg': self._viz.generate_svg_state(
                self._viz.capture_state(self.session, self.detector)
            ) if self.session else None,
            'history': [
                {
                    'state': s.thinking_state,
                    'confidence': s.confidence,
                    'timestamp': s.timestamp.isoformat()
                }
                for s in self._viz.get_history(20)
            ]
        }
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        if hasattr(self._cache, 'stats'):
            return self._cache.stats
        return {}
    
    def get_plugin_info(self) -> Dict[str, Any]:
        """Get plugin information."""
        return {
            'loaded': self._plugin_manager.loaded_plugins,
            'available_hooks': [h.value for h in PluginHook]
        }
    
    def load_plugin(self, plugin_path: str) -> bool:
        """Load a plugin."""
        return self._plugin_manager.load_plugin(plugin_path)
    
    def unload_plugin(self, name: str) -> bool:
        """Unload a plugin."""
        return self._plugin_manager.unload_plugin(name)
    
    def save_session(self) -> None:
        """Save session to database."""
        if not self.session:
            return
        
        data = {
            'thoughts': [
                {
                    'content': t.content,
                    'timestamp': t.timestamp.isoformat(),
                    'emotions': t.emotions_detected,
                    'themes': t.themes,
                }
                for t in self.session.thoughts
            ],
            'values': {
                k: {
                    'importance': v.importance,
                    'times_mentioned': v.times_mentioned,
                    'quotes': v.context_quotes,
                }
                for k, v in self.session.values_identified.items()
            },
            'options': {
                k: {
                    'pros': v.pros,
                    'cons': v.cons,
                    'fears': v.fears,
                    'hopes': v.hopes,
                }
                for k, v in self.session.options.items()
            },
            'insights': self.get_insights(),
        }
        
        self.db.execute('''
            INSERT OR REPLACE INTO sessions (session_id, started, decision_topic, state, data)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            self.session.session_id,
            self.session.started.isoformat(),
            self.session.decision_topic,
            self.session.state.value,
            json.dumps(data)
        ))
        self.db.commit()
    
    def end_session(self) -> Dict[str, Any]:
        """End and summarize session."""
        if not self.session:
            return {}
        
        self.save_session()
        
        summary = {
            'session_id': self.session.session_id,
            'topic': self.session.decision_topic,
            'duration_minutes': (datetime.now() - self.session.started).seconds / 60,
            'final_state': self.session.state.value,
            'thoughts_processed': len(self.session.thoughts),
            'values_discovered': list(self.session.values_identified.keys()),
            'options_explored': list(self.session.options.keys()),
            'insights': self.get_insights(),
            'status': self.get_status(),
            'cache_stats': self.get_cache_stats(),
        }
        
        # Cleanup cloud session
        if self._session_manager:
            self._session_manager.delete_session(self.session.session_id)
        
        self.session = None
        return summary
    
    def shutdown(self):
        """Clean shutdown."""
        self._parallel.shutdown()
        if self.session:
            self.save_session()


# =============================================================================
# CLI INTERFACE
# =============================================================================

def run_cli():
    """Run ThinkMate v2 CLI."""
    
    print("""
╔═══════════════════════════════════════════════════════════════════════════════╗
║                           THINKMATE v2.0                                       ║
║                   A Cognitive Companion for Hard Decisions                     ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║  NEW IN v2:                                                                   ║
║    • Performance: Caching, parallel processing                                ║
║    • Visualization: Real-time cognitive state tracking                        ║
║    • Plugins: Third-party module support                                      ║
║    • Cloud Ready: Distributed sessions, WebSocket                             ║
╚═══════════════════════════════════════════════════════════════════════════════╝

Commands:
  insights  - See patterns I'm noticing
  status    - View session status
  viz       - Show visualization data
  cache     - Show cache statistics
  plugins   - Show loaded plugins
  simulate [option] - Explore a future path
  quit      - End session
""")
    
    mate = ThinkMateV2()
    
    topic = input("\nWhat decision are you wrestling with?\n> ").strip()
    if not topic or topic.lower() == 'quit':
        print("Take care. The door is always open.")
        return
    
    print(f"\n{mate.start_session(topic)}\n")
    
    while True:
        try:
            user_input = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        
        if not user_input:
            continue
        
        if user_input.lower() == 'quit':
            summary = mate.end_session()
            print("\n" + "="*60)
            print("SESSION SUMMARY")
            print("="*60)
            print(f"Topic: {summary.get('topic', 'N/A')}")
            print(f"Duration: {summary.get('duration_minutes', 0):.1f} minutes")
            print(f"Final state: {summary.get('final_state', 'N/A')}")
            print(f"\nCache hit rate: {summary.get('cache_stats', {}).get('local', {}).get('hit_rate', 0):.1%}")
            print(f"\nInsights:")
            for insight in summary.get('insights', []):
                print(f"  • {insight}")
            print("\nTake care. Trust yourself.")
            mate.shutdown()
            break
        
        elif user_input.lower() == 'insights':
            insights = mate.get_insights()
            print("\n" + "-"*40)
            print("PATTERNS I'M NOTICING:")
            print("-"*40)
            for insight in insights:
                print(f"  • {insight}")
            print("-"*40 + "\n")
            continue
        
        elif user_input.lower() == 'status':
            status = mate.get_status()
            print("\n" + "-"*40)
            print("SESSION STATUS:")
            print("-"*40)
            print(f"  State: {status.get('state', 'unknown')}")
            print(f"  Thoughts: {status.get('thoughts_processed', 0)}")
            print(f"  Values: {', '.join(status.get('values_identified', [])) or 'none yet'}")
            print(f"  Options: {', '.join(status.get('options_identified', [])) or 'none yet'}")
            print(f"  Themes: {', '.join(t[0] for t in status.get('dominant_themes', []))}")
            print(f"  Emotional trend: {status.get('emotional_trend', 'N/A')}")
            print("-"*40 + "\n")
            continue
        
        elif user_input.lower() == 'viz':
            viz = mate.get_visualization()
            print("\n" + "-"*40)
            print("VISUALIZATION DATA:")
            print("-"*40)
            chart = viz.get('chart_data', {})
            print(f"  Current state: {chart.get('current_state', 'unknown')}")
            print(f"  Themes: {chart.get('themes', {})}")
            print(f"  Values: {chart.get('values', {})}")
            print("-"*40 + "\n")
            continue
        
        elif user_input.lower() == 'cache':
            stats = mate.get_cache_stats()
            print("\n" + "-"*40)
            print("CACHE STATISTICS:")
            print("-"*40)
            local = stats.get('local', {})
            print(f"  Hits: {local.get('hits', 0)}")
            print(f"  Misses: {local.get('misses', 0)}")
            print(f"  Hit rate: {local.get('hit_rate', 0):.1%}")
            print(f"  Size: {local.get('size', 0)} / {local.get('max_size', 0)}")
            print("-"*40 + "\n")
            continue
        
        elif user_input.lower() == 'plugins':
            info = mate.get_plugin_info()
            print("\n" + "-"*40)
            print("PLUGINS:")
            print("-"*40)
            loaded = info.get('loaded', {})
            if loaded:
                for name, meta in loaded.items():
                    print(f"  • {name} v{meta.version} - {meta.description}")
            else:
                print("  No plugins loaded")
            print(f"\nAvailable hooks: {', '.join(info.get('available_hooks', []))}")
            print("-"*40 + "\n")
            continue
        
        elif user_input.lower().startswith('simulate '):
            option = user_input[9:].strip()
            simulation = mate.simulate_future(option)
            if 'error' in simulation:
                print(f"\n{simulation['error']}")
                print(f"Available options: {', '.join(mate.session.options.keys())}\n")
            else:
                print("\n" + "-"*40)
                print(f"IMAGINING {simulation['timeframe'].upper()} FROM NOW:")
                print("-"*40)
                for pos in simulation.get('likely_positives', []):
                    print(f"  + {pos}")
                for chal in simulation.get('likely_challenges', []):
                    print(f"  - {chal}")
                print("-"*40 + "\n")
            continue
        
        mate.think(user_input)
        response = mate.respond()
        print(f"\n{response}\n")


if __name__ == "__main__":
    run_cli()
