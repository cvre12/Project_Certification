from dataclasses import dataclass
from pathlib import Path


NLP_MODEL_NAME = "en_core_web_sm"
NLP_MODEL_VERSION = "3.8.0"


@dataclass(frozen=True, slots=True)
class RuntimeConfig:
    skill_root: Path
    source_dify_yaml: Path
    typst_executable: Path

    def __post_init__(self) -> None:
        object.__setattr__(self, "skill_root", Path(self.skill_root))
        object.__setattr__(self, "source_dify_yaml", Path(self.source_dify_yaml))
        object.__setattr__(self, "typst_executable", Path(self.typst_executable))

    @property
    def runs_root(self) -> Path:
        return self.skill_root / ".runs"

    @property
    def database_path(self) -> Path:
        return self.skill_root / "data" / "used_names.sqlite3"
