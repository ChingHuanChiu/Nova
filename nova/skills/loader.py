from pathlib import Path
from typing import List

from nova.common.exceptions import SkillLoadError


class SkillLoader:
    """Minimal skill source loader for DeepAgents.

    DeepAgents `skills` parameter expects a list of source directories.
    Each source directory should contain one or more skill subdirectories,
    and each skill subdirectory should include `SKILL.md`.
    """
    
    def __init__(self, skills_dir: str):
        """Initialize skill loader with a source directory path."""
        self.skills_dir = Path(skills_dir)
        if not self.skills_dir.exists():
            raise SkillLoadError(
                f"Skills directory does not exist: {skills_dir}",
                details={"skills_dir": skills_dir},
            )

    def get_skill_sources(self, ensure_non_empty: bool = False) -> List[str]:
        """Get skill source directories for DeepAgents `skills` parameter.

        DeepAgents expects source directories (not individual skill folders).

        Args:
            ensure_non_empty: If True, load skills first and return [] when no valid
                skills are found.

        Returns:
            List containing this loader's skills root directory, or empty list.
        """
        if ensure_non_empty:
            if not self._has_any_valid_skill():
                return []

        return [str(self.skills_dir)]

    def _has_any_valid_skill(self) -> bool:
        """Return True if any subdirectory contains `SKILL.md`."""
        try:
            for skill_dir in self.skills_dir.iterdir():
                if not skill_dir.is_dir():
                    continue
                if (skill_dir / "SKILL.md").exists():
                    return True
            return False
        except Exception as e:
            return False