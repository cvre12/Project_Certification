from pathlib import Path

from pydantic import BaseModel, ConfigDict


class RuntimeConfig(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    skill_root: Path
    source_dify_yaml: Path
    typst_executable: Path

    @property
    def runs_root(self) -> Path:
        return self.skill_root / ".runs"

    @property
    def database_path(self) -> Path:
        return self.skill_root / "data" / "used_names.sqlite3"
