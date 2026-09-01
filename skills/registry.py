"""
Skills Framework — Skill Registry.

Automatic discovery, registration, and management of skills.
Supports dynamic loading and runtime enable/disable.
"""

from __future__ import annotations

import importlib
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Type

from skills.base import BaseSkill
from skills.interfaces import SkillCategory, SkillMetadata, SkillStatus

logger = logging.getLogger("nyra.skills.registry")


class SkillRegistry:
    """
    Central registry for all Nyra skills.

    Provides:
    - Registration of skill classes
    - Auto-discovery from skills/ directory
    - Lookup by ID, category, or tags
    - Enable/disable at runtime
    """

    def __init__(self) -> None:
        self._skills: Dict[str, BaseSkill] = {}
        self._classes: Dict[str, Type[BaseSkill]] = {}
        self._discovery_paths: List[str] = []

    def register(
        self,
        skill_class: Type[BaseSkill],
        *,
        instance: Optional[BaseSkill] = None,
    ) -> SkillMetadata:
        """
        Register a skill class.

        Args:
            skill_class: The skill class to register.
            instance: Optional pre-created instance.

        Returns:
            The skill metadata.
        """
        skill = instance or skill_class()
        meta = skill.metadata

        if meta.id in self._skills:
            logger.warning(
                "Overwriting existing skill: %s", meta.id,
            )

        self._skills[meta.id] = skill
        self._classes[meta.id] = skill_class
        logger.info(
            "Registered skill: %s (v%s, category=%s)",
            meta.id, meta.version, meta.category.value,
        )
        return meta

    def unregister(self, skill_id: str) -> bool:
        """Unregister a skill by ID."""
        if skill_id in self._skills:
            del self._skills[skill_id]
            self._classes.pop(skill_id, None)
            logger.info("Unregistered skill: %s", skill_id)
            return True
        return False

    def get_skill(self, skill_id: str) -> Optional[BaseSkill]:
        """Get a skill instance by ID."""
        return self._skills.get(skill_id)

    def get_metadata(self, skill_id: str) -> Optional[SkillMetadata]:
        """Get skill metadata by ID."""
        skill = self._skills.get(skill_id)
        return skill.metadata if skill else None

    def has_skill(self, skill_id: str) -> bool:
        """Check if a skill is registered."""
        return skill_id in self._skills

    def get_all_skills(self) -> Dict[str, BaseSkill]:
        """Get all registered skills."""
        return dict(self._skills)

    def get_all_metadata(self) -> Dict[str, SkillMetadata]:
        """Get metadata for all registered skills."""
        return {
            sid: skill.metadata
            for sid, skill in self._skills.items()
        }

    def get_active_skills(self) -> Dict[str, BaseSkill]:
        """Get all active (enabled) skills."""
        return {
            sid: skill
            for sid, skill in self._skills.items()
            if skill.is_active
        }

    def get_skills_by_category(
        self,
        category: SkillCategory,
    ) -> Dict[str, BaseSkill]:
        """Get all skills in a category."""
        return {
            sid: skill
            for sid, skill in self._skills.items()
            if skill.metadata.category == category
        }

    def get_skills_by_tag(self, tag: str) -> Dict[str, BaseSkill]:
        """Get all skills with a specific tag."""
        return {
            sid: skill
            for sid, skill in self._skills.items()
            if tag in skill.metadata.tags
        }

    def search_skills(self, query: str) -> List[SkillMetadata]:
        """
        Search skills by name, description, or tags.

        Simple substring matching — can be enhanced with
        semantic search later.
        """
        query_lower = query.lower()
        results = []
        for skill in self._skills.values():
            meta = skill.metadata
            if (
                query_lower in meta.name.lower()
                or query_lower in meta.description.lower()
                or any(query_lower in t.lower() for t in meta.tags)
            ):
                results.append(meta)
        return results

    def enable_skill(self, skill_id: str) -> bool:
        """Enable a skill."""
        skill = self._skills.get(skill_id)
        if skill:
            skill.enable()
            return True
        return False

    def disable_skill(self, skill_id: str) -> bool:
        """Disable a skill."""
        skill = self._skills.get(skill_id)
        if skill:
            skill.disable()
            return True
        return False

    def get_skill_permissions(self) -> Dict[str, List]:
        """Get permission requirements for all skills."""
        return {
            sid: skill.metadata.required_permissions
            for sid, skill in self._skills.items()
        }

    # ----------------------------------------------------------
    # Auto-discovery
    # ----------------------------------------------------------

    def discover_from_directory(
        self,
        directory: str,
    ) -> List[SkillMetadata]:
        """
        Auto-discover and register skills from a directory.

        Looks for Python modules that define classes extending BaseSkill.
        """
        discovered = []
        directory_path = Path(directory)

        if not directory_path.exists():
            logger.warning("Discovery directory does not exist: %s", directory)
            return discovered

        for py_file in directory_path.glob("*.py"):
            if py_file.name.startswith("_"):
                continue

            try:
                module_name = f"skills.{py_file.stem}"
                module = importlib.import_module(module_name)
                self._scan_module(module, discovered)
            except Exception as e:
                logger.warning(
                    "Failed to load module %s: %s", py_file.name, e,
                )

        self._discovery_paths.append(directory)
        return discovered

    def discover_package(self) -> List[SkillMetadata]:
        """
        Auto-discover skills from the skills/ package.

        Scans all Python modules in the skills directory
        for BaseSkill subclasses.
        """
        discovered = []
        skills_dir = Path(__file__).parent

        for py_file in skills_dir.glob("*.py"):
            if py_file.name.startswith("_"):
                continue
            if py_file.name in ("base.py", "interfaces.py", "result.py",
                                "context.py", "permissions.py", "registry.py",
                                "router.py", "executor.py"):
                continue

            try:
                module_name = f"skills.{py_file.stem}"
                if module_name in importlib.sys.modules:
                    module = importlib.sys.modules[module_name]
                else:
                    module = importlib.import_module(module_name)
                self._scan_module(module, discovered)
            except Exception as e:
                logger.warning(
                    "Failed to discover from %s: %s", py_file.name, e,
                )

        return discovered

    def _scan_module(
        self,
        module: Any,
        discovered: List[SkillMetadata],
    ) -> None:
        """Scan a module for BaseSkill subclasses."""
        for attr_name in dir(module):
            attr = getattr(module, attr_name)
            if (
                isinstance(attr, type)
                and issubclass(attr, BaseSkill)
                and attr is not BaseSkill
            ):
                try:
                    meta = self.register(attr)
                    discovered.append(meta)
                except Exception as e:
                    logger.warning(
                        "Failed to register %s: %s", attr_name, e,
                    )

    def create_from_config(
        self,
        config: Dict[str, Any],
    ) -> Optional[BaseSkill]:
        """
        Create a skill from a configuration dict.

        Config must have 'class_path' pointing to a BaseSkill subclass.
        """
        class_path = config.get("class_path")
        if not class_path:
            logger.error("Missing 'class_path' in skill config")
            return None

        try:
            module_path, class_name = class_path.rsplit(".", 1)
            module = importlib.import_module(module_path)
            skill_class = getattr(module, class_name)

            if not (isinstance(skill_class, type)
                    and issubclass(skill_class, BaseSkill)):
                logger.error("%s is not a BaseSkill subclass", class_path)
                return None

            skill = skill_class()
            self.register(skill_class, instance=skill)
            return skill

        except Exception as e:
            logger.error("Failed to create skill from config: %s", e)
            return None

    @property
    def skill_count(self) -> int:
        """Get the number of registered skills."""
        return len(self._skills)

    @property
    def active_count(self) -> int:
        """Get the number of active skills."""
        return len(self.get_active_skills())
