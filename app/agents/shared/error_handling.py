import asyncio
import time
from datetime import datetime, timedelta
from enum import Enum
from functools import wraps
from typing import Any, Callable, Dict, Optional, TypeVar, Union
from dataclasses import dataclass

from app.core.config import logger

T = TypeVar('T')


class ErrorSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(Enum):
    NETWORK = "network"
    DATABASE = "database"
    VALIDATION = "validation"
    EXTERNAL_API = "external_api"
    BUSINESS_LOGIC = "business_logic"
    UNKNOWN = "unknown"


@dataclass
class ErrorContext:
    user_id: int
    action: str
    tool_name: str
    attempt: int
    max_attempts: int
    error_message: str
    error_category: ErrorCategory
    severity: ErrorSeverity
    timestamp: datetime
    user_input: Optional[str] = None
    additional_context: Optional[Dict[str, Any]] = None


class CircuitBreakerState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = CircuitBreakerState.CLOSED

    def can_execute(self) -> bool:
        if self.state == CircuitBreakerState.CLOSED:
            return True
        elif self.state == CircuitBreakerState.OPEN:
            if time.time() - self.last_failure_time > self.timeout:
                self.state = CircuitBreakerState.HALF_OPEN
                return True
            return False
        elif self.state == CircuitBreakerState.HALF_OPEN:
            return True
        return False

    def record_success(self):
        self.failure_count = 0
        self.state = CircuitBreakerState.CLOSED

    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitBreakerState.OPEN


class ErrorHandler:
    def __init__(self):
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.error_history: Dict[int, list] = {}  # user_id -> list of recent errors

    def get_circuit_breaker(self, tool_name: str) -> CircuitBreaker:
        if tool_name not in self.circuit_breakers:
            self.circuit_breakers[tool_name] = CircuitBreaker()
        return self.circuit_breakers[tool_name]

    def should_retry(self, error_context: ErrorContext) -> bool:
        """Determine if an error should be retried based on context"""
        if error_context.attempt >= error_context.max_attempts:
            return False

        # Don't retry validation errors
        if error_context.error_category == ErrorCategory.VALIDATION:
            return False

        # Don't retry critical errors
        if error_context.severity == ErrorSeverity.CRITICAL:
            return False

        # Check circuit breaker
        circuit_breaker = self.get_circuit_breaker(error_context.tool_name)
        return circuit_breaker.can_execute()

    def get_retry_delay(self, attempt: int) -> float:
        """Calculate exponential backoff delay"""
        return min(2 ** attempt, 30)  # Max 30 seconds

    def categorize_error(self, error: Exception) -> tuple[ErrorCategory, ErrorSeverity]:
        """Categorize error type and severity"""
        error_str = str(error).lower()
        
        if "connection" in error_str or "timeout" in error_str or "network" in error_str:
            return ErrorCategory.NETWORK, ErrorSeverity.MEDIUM
        elif "database" in error_str or "sql" in error_str or "connection pool" in error_str:
            return ErrorCategory.DATABASE, ErrorSeverity.HIGH
        elif "validation" in error_str or "invalid" in error_str or "required" in error_str:
            return ErrorCategory.VALIDATION, ErrorSeverity.LOW
        elif "api" in error_str or "rate limit" in error_str:
            return ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM
        else:
            return ErrorCategory.UNKNOWN, ErrorSeverity.MEDIUM

    def get_user_friendly_message(self, error_context: ErrorContext) -> str:
        """Generate user-friendly error messages based on context"""
        if error_context.error_category == ErrorCategory.NETWORK:
            return "🌐 Tive um probleminha de conexão. Vou tentar novamente em alguns segundos..."
        elif error_context.error_category == ErrorCategory.DATABASE:
            return "📊 Estou com dificuldades para acessar seus dados. Aguarde um momento enquanto resolvo isso..."
        elif error_context.error_category == ErrorCategory.VALIDATION:
            return f"⚠️ Preciso de mais informações para {error_context.action}. Pode me dar mais detalhes?"
        elif error_context.error_category == ErrorCategory.EXTERNAL_API:
            return "🔄 Estou consultando informações externas e está demorando um pouco. Aguarde..."
        else:
            return f"🤖 Tive um problema técnico ao {error_context.action}. Deixe-me tentar de novo..."

    def get_fallback_message(self, error_context: ErrorContext) -> str:
        """Generate fallback message when all retries are exhausted"""
        action_messages = {
            "registrar refeição": "registrar sua refeição. Que tal me contar o que você comeu de forma mais simples? Ex: 'Comi arroz e feijão no almoço'",
            "listar refeições": "mostrar suas refeições. Posso te ajudar de outra forma? Talvez registrar uma nova refeição?",
            "buscar detalhes": "buscar os detalhes dessa refeição. Pode me falar o nome da refeição que você quer saber?",
            "atualizar refeição": "atualizar a refeição. Vamos tentar de novo? Me diga o que você gostaria de mudar.",
            "excluir refeição": "remover a refeição. Você pode me dizer o nome da refeição que quer excluir?",
            "resumo diário": "mostrar seu resumo de hoje. Quer que eu te ajude registrando uma nova refeição?",
            "buscar informações nutricionais": "encontrar informações nutricionais. Que tal me contar sobre os alimentos de forma mais simples?"
        }
        
        fallback = action_messages.get(error_context.action, "completar sua solicitação")
        return f"😔 Não consegui {fallback}"

    def record_error(self, user_id: int, error_context: ErrorContext):
        """Record error in user's history for pattern analysis"""
        if user_id not in self.error_history:
            self.error_history[user_id] = []
        
        self.error_history[user_id].append(error_context)
        
        # Keep only last 10 errors per user
        if len(self.error_history[user_id]) > 10:
            self.error_history[user_id] = self.error_history[user_id][-10:]

    def is_user_experiencing_issues(self, user_id: int) -> bool:
        """Check if user is experiencing repeated issues"""
        if user_id not in self.error_history:
            return False
        
        recent_errors = [
            error for error in self.error_history[user_id]
            if error.timestamp > datetime.now() - timedelta(minutes=5)
        ]
        
        return len(recent_errors) >= 3


# Global error handler instance
error_handler = ErrorHandler()


def with_error_handling(
    action: str,
    max_retries: int = 3,
    fallback_result: Optional[str] = None
):
    """Decorator for tool functions with comprehensive error handling"""
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            state = None
            for arg in args:
                if hasattr(arg, 'get') and 'patient_id' in str(arg):
                    state = arg
                    break
            
            if not state:
                # Try to find state in kwargs
                for value in kwargs.values():
                    if hasattr(value, 'get') and isinstance(value, dict) and 'patient_id' in value:
                        state = value
                        break
            
            user_id = state.get('patient_id') if state else 0
            tool_name = func.__name__.replace('_tool', '')
            
            circuit_breaker = error_handler.get_circuit_breaker(tool_name)
            
            if not circuit_breaker.can_execute():
                logger.warning(f"Circuit breaker OPEN for {tool_name}")
                return fallback_result or error_handler.get_fallback_message(
                    ErrorContext(
                        user_id=user_id,
                        action=action,
                        tool_name=tool_name,
                        attempt=0,
                        max_attempts=max_retries,
                        error_message="Circuit breaker open",
                        error_category=ErrorCategory.BUSINESS_LOGIC,
                        severity=ErrorSeverity.HIGH,
                        timestamp=datetime.now()
                    )
                )
            
            for attempt in range(max_retries + 1):
                try:
                    result = await func(*args, **kwargs)
                    circuit_breaker.record_success()
                    return result
                
                except Exception as e:
                    error_category, severity = error_handler.categorize_error(e)
                    error_context = ErrorContext(
                        user_id=user_id,
                        action=action,
                        tool_name=tool_name,
                        attempt=attempt + 1,
                        max_attempts=max_retries,
                        error_message=str(e),
                        error_category=error_category,
                        severity=severity,
                        timestamp=datetime.now(),
                        user_input=kwargs.get('user_input')
                    )
                    
                    logger.error(f"Error in {tool_name} (attempt {attempt + 1}/{max_retries}): {e}", exc_info=True)
                    error_handler.record_error(user_id, error_context)
                    circuit_breaker.record_failure()
                    
                    # Don't retry if it's not retryable
                    if not error_handler.should_retry(error_context):
                        return fallback_result or error_handler.get_fallback_message(error_context)
                    
                    # If this is the last attempt, return fallback
                    if attempt == max_retries:
                        return fallback_result or error_handler.get_fallback_message(error_context)
                    
                    # Wait before retry (exponential backoff)
                    delay = error_handler.get_retry_delay(attempt)
                    logger.info(f"Retrying {tool_name} in {delay} seconds...")
                    
                    # For non-critical errors, show user-friendly message during retry
                    if severity != ErrorSeverity.CRITICAL and attempt < max_retries:
                        # Note: In a real implementation, you might want to send this message
                        # to the user via the WhatsApp client
                        pass
                    
                    await asyncio.sleep(delay)
            
            # This should never be reached, but just in case
            return fallback_result or error_handler.get_fallback_message(error_context)
        
        return wrapper
    return decorator


def with_graceful_degradation(fallback_func: Optional[Callable] = None):
    """Decorator that provides graceful degradation when tools fail"""
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                logger.error(f"Tool {func.__name__} failed, attempting graceful degradation: {e}")
                
                if fallback_func:
                    try:
                        return await fallback_func(*args, **kwargs)
                    except Exception as fallback_error:
                        logger.error(f"Fallback function also failed: {fallback_error}")
                
                # Return a helpful message instead of crashing
                return f"🤖 Estou com dificuldades técnicas no momento. Que tal tentar me contar de forma mais simples o que você precisa?"
        
        return wrapper
    return decorator