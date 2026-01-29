"""
配置管理器
"""

from pathlib import Path
from typing import Optional

import yaml
from loguru import logger

from ..models import SkillsConfig, SourceConfig, SourceType


class ConfigManager:
    """配置管理器 - 负责读写 sources.yaml"""
    
    DEFAULT_CONFIG_NAME = "sources.yaml"
    
    def __init__(self, baseDir: Optional[Path] = None):
        """
        初始化配置管理器
        
        Args:
            baseDir: 基础目录，默认为当前文件所在目录的父级
        """
        if baseDir is None:
            # 默认使用项目根目录
            self.baseDir = Path(__file__).parent.parent.parent.parent
        else:
            self.baseDir = Path(baseDir)
        
        self.configPath = self.baseDir / self.DEFAULT_CONFIG_NAME
        self._config: Optional[SkillsConfig] = None
        logger.debug(f"配置管理器初始化 | baseDir={self.baseDir}")
    
    def load(self) -> SkillsConfig:
        """加载配置文件"""
        if self._config is not None:
            return self._config
        
        if not self.configPath.exists():
            logger.info(f"配置文件不存在，创建默认配置 | path={self.configPath}")
            self._config = self._createDefaultConfig()
            self.save()
        else:
            logger.debug(f"加载配置文件 | path={self.configPath}")
            with open(self.configPath, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            self._config = SkillsConfig(**data)
        
        return self._config
    
    def save(self) -> None:
        """保存配置文件"""
        if self._config is None:
            return
        
        data = self._config.model_dump(mode="json", exclude_none=True)
        
        with open(self.configPath, "w", encoding="utf-8") as f:
            yaml.dump(
                data, 
                f, 
                default_flow_style=False, 
                allow_unicode=True,
                sort_keys=False
            )
        
        logger.info(f"配置已保存 | path={self.configPath}")
    
    def addSource(self, source: SourceConfig) -> bool:
        """
        添加技能源
        
        Args:
            source: 源配置
            
        Returns:
            是否成功添加
        """
        config = self.load()
        
        # 检查是否已存在
        if config.getSource(source.name):
            logger.warning(f"技能源已存在 | name={source.name}")
            return False
        
        config.sources.append(source)
        self.save()
        logger.info(f"添加技能源 | name={source.name} type={source.type}")
        return True
    
    def removeSource(self, name: str) -> bool:
        """
        移除技能源
        
        Args:
            name: 源名称
            
        Returns:
            是否成功移除
        """
        config = self.load()
        
        originalLen = len(config.sources)
        config.sources = [s for s in config.sources if s.name != name]
        
        if len(config.sources) == originalLen:
            logger.warning(f"技能源不存在 | name={name}")
            return False
        
        # 同时移除启用配置
        if name in config.enabledSkills:
            del config.enabledSkills[name]
        
        self.save()
        logger.info(f"移除技能源 | name={name}")
        return True
    
    def enableSource(self, name: str, enabled: bool = True) -> bool:
        """启用/禁用技能源"""
        config = self.load()
        source = config.getSource(name)
        
        if not source:
            logger.warning(f"技能源不存在 | name={name}")
            return False
        
        source.enabled = enabled
        self.save()
        logger.info(f"{'启用' if enabled else '禁用'}技能源 | name={name}")
        return True
    
    def enableSkill(self, sourceName: str, skillName: str) -> bool:
        """
        启用指定技能
        
        Args:
            sourceName: 源名称
            skillName: 技能名称，或 "all" 表示全部
        """
        config = self.load()
        source = config.getSource(sourceName)
        
        if not source:
            logger.warning(f"技能源不存在 | name={sourceName}")
            return False
        
        if sourceName not in config.enabledSkills:
            config.enabledSkills[sourceName] = []
        
        currentList = config.enabledSkills[sourceName]
        
        if skillName == "all":
            # 启用全部
            config.enabledSkills[sourceName] = ["all"]
        elif "all" in currentList:
            # 已经是全部启用，无需操作
            pass
        elif skillName not in currentList:
            currentList.append(skillName)
        
        self.save()
        logger.info(f"启用技能 | source={sourceName} skill={skillName}")
        return True
    
    def disableSkill(self, sourceName: str, skillName: str) -> bool:
        """
        禁用指定技能
        
        Args:
            sourceName: 源名称
            skillName: 技能名称，或 "all" 表示全部
        """
        config = self.load()
        source = config.getSource(sourceName)
        
        if not source:
            logger.warning(f"技能源不存在 | name={sourceName}")
            return False
        
        if sourceName not in config.enabledSkills:
            config.enabledSkills[sourceName] = ["all"]
        
        currentList = config.enabledSkills[sourceName]
        
        if skillName == "all":
            # 禁用全部
            config.enabledSkills[sourceName] = []
        elif "all" in currentList:
            # 从全部启用变为排除某个：需要列出所有技能再移除
            # 这里简化处理：设为空列表（禁用全部）
            # 更好的做法是获取所有技能列表，但这需要 SourceManager
            logger.warning(f"从 'all' 状态禁用单个技能，将禁用该源全部技能")
            config.enabledSkills[sourceName] = []
        elif skillName in currentList:
            currentList.remove(skillName)
        
        self.save()
        logger.info(f"禁用技能 | source={sourceName} skill={skillName}")
        return True
    
    def getEnabledSkillsForSource(self, sourceName: str) -> list[str]:
        """获取源启用的技能列表"""
        config = self.load()
        return config.enabledSkills.get(sourceName, ["all"])
    
    def _createDefaultConfig(self) -> SkillsConfig:
        """创建默认配置"""
        return SkillsConfig(
            sources=[
                SourceConfig(
                    name="local",
                    type=SourceType.LOCAL,
                    path="sources/local",
                    enabled=True,
                )
            ],
            enabledSkills={
                "local": ["all"]
            }
        )
