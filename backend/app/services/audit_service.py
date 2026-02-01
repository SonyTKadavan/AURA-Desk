"""
Audit Service
Audit logging and retrieval operations.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
import json

from app.models import AuditLog, User
from app.core.logging import logger


class AuditService:
    """Service for audit log operations."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def log_action(
        self,
        action: str,
        actor_type: str,
        resource_type: str,
        resource_id: str = None,
        details: Dict[str, Any] = None,
        reason: str = None,
        actor_id: int = None,
        ip_address: str = None,
        user_agent: str = None
    ) -> AuditLog:
        """
        Create an audit log entry.
        
        Args:
            action: Action performed
            actor_type: Type of actor (USER, SYSTEM, ML, ASSIGNMENT_ENGINE)
            resource_type: Type of resource affected
            resource_id: ID of the affected resource
            details: Additional details as dict
            reason: Reason for the action
            actor_id: User ID performing the action
            ip_address: Client IP address
            user_agent: Client user agent
            
        Returns:
            Created AuditLog object
        """
        log_entry = AuditLog(
            action=action,
            actor_type=actor_type,
            resource_type=resource_type,
            resource_id=resource_id,
            details=json.dumps(details) if details else None,
            reason=reason,
            actor_id=actor_id,
            ip_address=ip_address,
            user_agent=user_agent
        )
        
        self.db.add(log_entry)
        self.db.commit()
        self.db.refresh(log_entry)
        
        return log_entry
    
    def get_logs(
        self,
        action: str = None,
        resource_type: str = None,
        resource_id: str = None,
        actor_id: int = None,
        start_date: datetime = None,
        end_date: datetime = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[AuditLog]:
        """
        Query audit logs with filters.
        """
        query = self.db.query(AuditLog)
        
        if action:
            query = query.filter(AuditLog.action == action)
        if resource_type:
            query = query.filter(AuditLog.resource_type == resource_type)
        if resource_id:
            query = query.filter(AuditLog.resource_id == resource_id)
        if actor_id:
            query = query.filter(AuditLog.actor_id == actor_id)
        if start_date:
            query = query.filter(AuditLog.timestamp >= start_date)
        if end_date:
            query = query.filter(AuditLog.timestamp <= end_date)
        
        return query.order_by(
            AuditLog.timestamp.desc()
        ).offset(offset).limit(limit).all()
    
    def get_logs_for_resource(
        self,
        resource_type: str,
        resource_id: str
    ) -> List[AuditLog]:
        """Get all audit logs for a specific resource."""
        return self.get_logs(
            resource_type=resource_type,
            resource_id=resource_id,
            limit=1000
        )
    
    def get_recent_logs(self, hours: int = 24) -> List[AuditLog]:
        """Get logs from the last N hours."""
        start_date = datetime.utcnow() - timedelta(hours=hours)
        return self.get_logs(start_date=start_date)
    
    def get_summary(self) -> Dict[str, Any]:
        """Get audit log summary statistics."""
        total = self.db.query(AuditLog).count()
        
        # Count by action type
        from sqlalchemy import func
        action_counts = self.db.query(
            AuditLog.action,
            func.count(AuditLog.id)
        ).group_by(AuditLog.action).all()
        
        return {
            "total_logs": total,
            "action_counts": {action: count for action, count in action_counts}
        }
