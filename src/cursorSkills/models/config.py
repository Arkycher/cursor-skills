"""
配置相关的 Pydantic 模型
"""

from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    """技能源类型"""
    GIT = "git"           # Git 仓库
    SYMLINK = "symlink"   # 软链接到本地目录
    LOCAL = "local"       # 本仓库内的本地目录


class SourceConfig(BaseModel):
    """技能源配置"""
    name: str = Field(..., description="源名称，唯一标识")
    type: SourceType = Field(..., description="源类型")
    enabled: bool = Field(default=True, description="是否启用")
    
    # Git 类型专用
    repo: Optional[str] = Field(default=None, description="Git 仓库 URL")
    branch: Optional[str] = Field(default="main", description="Git 分支")
    
    # 通用路径配置
    path: Optional[str] = Field(default=None, description="技能目录路径（相对于仓库根目录或本地路径）")
    target: Optional[str] = Field(default=None, description="软链接目标路径（symlink 类型）")
    
    def getSkillsDir(self, baseDir: Path) -> Path:
        """获取技能目录的实际路径"""
        if self.type == SourceType.LOCAL:
            return baseDir / (self.path or f"sources/{self.name}")
        elif self.type == SourceType.SYMLINK:
            return Path(self.target).expanduser() if self.target else baseDir / f"sources/{self.name}"
        else:  # GIT
            return baseDir / f"sources/{self.name}" / (self.path or "skills")
    
    def getLocalDir(self, baseDir: Path) -> Path:
        """获取本地存储目录"""
        if self.type == SourceType.LOCAL:
            return baseDir / (self.path or f"sources/{self.name}")
        else:
            return baseDir / f"sources/{self.name}"


class SkillsConfig(BaseModel):
    """主配置文件模型"""
    sources: list[SourceConfig] = Field(default_factory=list, description="技能源列表")
    enabledSkills: dict[str, list[str]] = Field(
        default_factory=dict, 
        description="启用的技能，key 为源名称，value 为技能列表（'all' 表示全部）"
    )
    
    def getSource(self, name: str) -> Optional[SourceConfig]:
        """根据名称获取源配置"""
        for source in self.sources:
            if source.name == name:
                return source
        return None
    
    def getEnabledSources(self) -> list[SourceConfig]:
        """获取所有启用的源"""
        return [s for s in self.sources if s.enabled]


class SkillInfo(BaseModel):
    """技能信息"""
    name: str = Field(..., description="技能名称")
    sourceName: str = Field(..., description="所属源名称")
    path: Path = Field(..., description="技能目录路径")
    description: Optional[str] = Field(default=None, description="技能描述")
    enabled: bool = Field(default=True, description="是否启用")
    
    @property
    def skillFile(self) -> Path:
        """获取 SKILL.md 文件路径"""
        return self.path / "SKILL.md"
    
    def hasSkillFile(self) -> bool:
        """检查是否存在 SKILL.md"""
        return self.skillFile.exists()
