from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass

from app.agents.shared.error_handling import error_handler, ErrorCategory, ErrorSeverity
from app.core.config import logger


@dataclass
class HealthMetrics:
    total_errors: int
    errors_by_category: Dict[str, int]
    errors_by_severity: Dict[str, int]
    users_with_issues: int
    circuit_breakers_open: int
    avg_retry_attempts: float
    most_problematic_tools: List[str]


class ErrorMonitor:
    """Monitor error patterns and system health"""
    
    def __init__(self):
        self.error_handler = error_handler
    
    def get_health_metrics(self, hours: int = 24) -> HealthMetrics:
        """Get system health metrics for the last N hours"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        total_errors = 0
        errors_by_category = {}
        errors_by_severity = {}
        users_with_issues = 0
        retry_attempts = []
        tool_errors = {}
        
        # Analyze error history
        for user_id, errors in self.error_handler.error_history.items():
            user_recent_errors = [
                error for error in errors 
                if error.timestamp > cutoff_time
            ]
            
            if user_recent_errors:
                if len(user_recent_errors) >= 3:
                    users_with_issues += 1
                
                for error in user_recent_errors:
                    total_errors += 1
                    
                    # Count by category
                    category = error.error_category.value
                    errors_by_category[category] = errors_by_category.get(category, 0) + 1
                    
                    # Count by severity
                    severity = error.severity.value
                    errors_by_severity[severity] = errors_by_severity.get(severity, 0) + 1
                    
                    # Track retry attempts
                    retry_attempts.append(error.attempt)
                    
                    # Track tool errors
                    tool_errors[error.tool_name] = tool_errors.get(error.tool_name, 0) + 1
        
        # Count open circuit breakers
        circuit_breakers_open = sum(
            1 for cb in self.error_handler.circuit_breakers.values()
            if cb.state.value == "open"
        )
        
        # Calculate average retry attempts
        avg_retry_attempts = sum(retry_attempts) / len(retry_attempts) if retry_attempts else 0
        
        # Get most problematic tools
        most_problematic_tools = sorted(
            tool_errors.items(), 
            key=lambda x: x[1], 
            reverse=True
        )[:5]
        most_problematic_tools = [tool for tool, _ in most_problematic_tools]
        
        return HealthMetrics(
            total_errors=total_errors,
            errors_by_category=errors_by_category,
            errors_by_severity=errors_by_severity,
            users_with_issues=users_with_issues,
            circuit_breakers_open=circuit_breakers_open,
            avg_retry_attempts=avg_retry_attempts,
            most_problematic_tools=most_problematic_tools
        )
    
    def get_user_error_summary(self, user_id: int, hours: int = 24) -> Dict:
        """Get error summary for a specific user"""
        if user_id not in self.error_handler.error_history:
            return {"status": "healthy", "recent_errors": 0, "issues": []}
        
        cutoff_time = datetime.now() - timedelta(hours=hours)
        recent_errors = [
            error for error in self.error_handler.error_history[user_id]
            if error.timestamp > cutoff_time
        ]
        
        if not recent_errors:
            return {"status": "healthy", "recent_errors": 0, "issues": []}
        
        error_categories = {}
        failed_tools = {}
        
        for error in recent_errors:
            category = error.error_category.value
            error_categories[category] = error_categories.get(category, 0) + 1
            failed_tools[error.tool_name] = failed_tools.get(error.tool_name, 0) + 1
        
        status = "experiencing_issues" if len(recent_errors) >= 3 else "minor_issues"
        
        return {
            "status": status,
            "recent_errors": len(recent_errors),
            "error_categories": error_categories,
            "failed_tools": failed_tools,
            "is_experiencing_issues": self.error_handler.is_user_experiencing_issues(user_id)
        }
    
    def log_health_summary(self):
        """Log a summary of system health"""
        metrics = self.get_health_metrics()
        
        logger.info(f"=== Error Handling Health Summary ===")
        logger.info(f"Total errors (24h): {metrics.total_errors}")
        logger.info(f"Users with issues: {metrics.users_with_issues}")
        logger.info(f"Circuit breakers open: {metrics.circuit_breakers_open}")
        logger.info(f"Average retry attempts: {metrics.avg_retry_attempts:.2f}")
        
        if metrics.errors_by_category:
            logger.info(f"Errors by category: {metrics.errors_by_category}")
        
        if metrics.errors_by_severity:
            logger.info(f"Errors by severity: {metrics.errors_by_severity}")
        
        if metrics.most_problematic_tools:
            logger.info(f"Most problematic tools: {metrics.most_problematic_tools}")
        
        logger.info(f"====================================")
    
    def reset_circuit_breaker(self, tool_name: str) -> bool:
        """Manually reset a circuit breaker"""
        if tool_name in self.error_handler.circuit_breakers:
            self.error_handler.circuit_breakers[tool_name].record_success()
            logger.info(f"Circuit breaker for {tool_name} manually reset")
            return True
        return False
    
    def get_recommendations(self) -> List[str]:
        """Get recommendations based on current error patterns"""
        recommendations = []
        metrics = self.get_health_metrics()
        
        if metrics.circuit_breakers_open > 0:
            recommendations.append(f"⚠️ {metrics.circuit_breakers_open} circuit breaker(s) are open. Consider investigating underlying issues.")
        
        if metrics.users_with_issues > 5:
            recommendations.append(f"🚨 {metrics.users_with_issues} users are experiencing repeated issues. Consider system-wide investigation.")
        
        if metrics.errors_by_category.get("database", 0) > 10:
            recommendations.append("💾 High number of database errors detected. Check database connectivity and performance.")
        
        if metrics.errors_by_category.get("network", 0) > 10:
            recommendations.append("🌐 High number of network errors detected. Check external API connectivity.")
        
        if metrics.avg_retry_attempts > 2.5:
            recommendations.append("🔄 High average retry attempts suggest underlying instability.")
        
        if not recommendations:
            recommendations.append("✅ System appears healthy based on recent error patterns.")
        
        return recommendations


# Global monitor instance
error_monitor = ErrorMonitor()