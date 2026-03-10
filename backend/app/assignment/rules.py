"""
Assignment Rules Module
Admin-defined rules for ticket routing and assignment.
"""

from typing import Dict, List, Set
from sqlalchemy.orm import Session

from app.models import CategoryDepartmentMapping, Department, SystemConfig
from app.core.logging import logger


class AssignmentRules:
    """
    Manages assignment rules defined by admin.
    Rules are deterministic and explainable.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self._category_dept_cache: Dict[str, int] = {}
    
    def get_department_for_category(self, category: str) -> int:
        """
        Get the department ID for a given category.
        Uses admin-defined mapping.
        
        Args:
            category: ML-classified category
            
        Returns:
            Department ID or None if not mapped
        """
        if not self._category_dept_cache:
            self._load_category_mappings()
        
        return self._category_dept_cache.get(category)
    
    def _load_category_mappings(self) -> None:
        """Load category-department mappings from database."""
        mappings = self.db.query(CategoryDepartmentMapping).all()
        self._category_dept_cache = {m.category: m.department_id for m in mappings}
        logger.debug(f"Loaded {len(mappings)} category-department mappings")
    
    def get_confidence_threshold(self) -> float:
        """Get admin-configured confidence threshold.
        
        Raises RuntimeError if the configuration is missing or invalid.
        The system must not silently fall back to a hardcoded value.
        """
        config = self.db.query(SystemConfig).filter(
            SystemConfig.key == "ml_confidence_threshold"
        ).first()
        
        if not config:
            raise RuntimeError(
                "ml_confidence_threshold is not configured. "
                "Set it via the admin config API before running classification."
            )
        
        try:
            return float(config.value)
        except ValueError:
            raise RuntimeError(
                f"Invalid ml_confidence_threshold value in configuration: '{config.value}'"
            )
    
    def get_assignment_strategy(self) -> str:
        """Get admin-configured assignment strategy."""
        config = self.db.query(SystemConfig).filter(
            SystemConfig.key == "assignment_strategy"
        ).first()
        
        return config.value if config else "lowest_load"
    
    def get_all_mappings(self) -> List[Dict]:
        """Get all category-department mappings."""
        mappings = self.db.query(
            CategoryDepartmentMapping, Department
        ).join(
            Department, CategoryDepartmentMapping.department_id == Department.id
        ).all()
        
        return [
            {
                "category": m.CategoryDepartmentMapping.category,
                "department_id": m.CategoryDepartmentMapping.department_id,
                "department_name": m.Department.name
            }
            for m in mappings
        ]
