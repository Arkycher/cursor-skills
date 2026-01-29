"""
安装器 - 负责将技能复制到 Cursor Skills 目录
"""

import shutil
from pathlib import Path
from typing import Optional

from loguru import logger

from ..models import SourceConfig, SkillInfo
from .config import ConfigManager
from .source import SourceManager


class Installer:
    """安装器 - 将技能复制到 ~/.cursor/skills/"""
    
    # 默认全局技能目录
    DEFAULT_SKILLS_DIR = Path.home() / ".cursor" / "skills"
    
    # 标记文件，用于识别本工具管理的目录
    MARKER_FILE = ".cursor-skills-managed"
    
    def __init__(self, configManager: ConfigManager, sourceManager: SourceManager):
        self.configManager = configManager
        self.sourceManager = sourceManager
        self.baseDir = configManager.baseDir
    
    def install(
        self,
        targetDir: Optional[Path] = None,
        sourceName: Optional[str] = None,
        skillNames: Optional[list[str]] = None,
        ignoreConfig: bool = False,
    ) -> dict:
        """
        安装技能到目标目录（复制方式）
        
        目录结构：
            ~/.cursor/skills/
            ├── superpowers/
            │   ├── brainstorming/
            │   └── tdd/
            └── anthropic-skills/
                └── pdf/
        
        Args:
            targetDir: 目标目录（默认 ~/.cursor/skills/）
            sourceName: 可选，只安装指定源
            skillNames: 可选，只安装指定技能（需要同时指定 sourceName）
            ignoreConfig: 忽略 enabledSkills 配置，安装全部
            
        Returns:
            安装结果统计
        """
        # 默认安装到用户全局目录
        skillsDir = targetDir or self.DEFAULT_SKILLS_DIR
        skillsDir = Path(skillsDir).expanduser().resolve()
        skillsDir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"安装目录 | path={skillsDir}")
        
        config = self.configManager.load()
        results = {
            "success": True,
            "sources": 0,
            "skills": 0,
            "errors": [],
        }
        
        # 获取要安装的源
        if sourceName:
            sources = [config.getSource(sourceName)]
            sources = [s for s in sources if s is not None and s.enabled]
        else:
            sources = config.getEnabledSources()
        
        if not sources:
            logger.warning("没有可安装的技能源")
            return results
        
        # 按源分组安装
        for source in sources:
            sourceSkillsDir = source.getSkillsDir(self.baseDir)
            
            if not sourceSkillsDir.exists():
                logger.warning(f"技能源目录不存在 | source={source.name} path={sourceSkillsDir}")
                continue
            
            # 获取启用的技能列表
            if ignoreConfig:
                enabledList = ["all"]
            else:
                enabledList = self.configManager.getEnabledSkillsForSource(source.name)
            
            # 如果禁用全部，跳过
            if enabledList == []:
                logger.info(f"源已禁用全部技能，跳过 | source={source.name}")
                continue
            
            # 命令行参数优先
            if skillNames:
                effectiveSkills = skillNames
            elif "all" in enabledList:
                effectiveSkills = None  # 表示全部
            else:
                effectiveSkills = enabledList
            
            # 检查源目录本身是否就是一个技能（直接包含 SKILL.md）
            isSingleSkill = (sourceSkillsDir / "SKILL.md").exists()
            
            if isSingleSkill:
                # 源目录本身就是一个技能
                targetSourceDir = skillsDir / source.name
                targetSourceDir.mkdir(parents=True, exist_ok=True)
                self._writeMarker(targetSourceDir)
                
                # 技能名使用目录名
                skillName = sourceSkillsDir.name
                targetPath = targetSourceDir / skillName
                if self._copySkill(sourceSkillsDir, targetPath, f"{source.name}/{skillName}"):
                    results["skills"] += 1
                results["sources"] += 1
                continue
            
            # 创建源目录
            targetSourceDir = skillsDir / source.name
            targetSourceDir.mkdir(parents=True, exist_ok=True)
            
            # 写入标记文件
            self._writeMarker(targetSourceDir)
            
            if effectiveSkills is None:
                # 安装所有技能
                for skillPath in sourceSkillsDir.iterdir():
                    if skillPath.is_dir() and not skillPath.name.startswith("."):
                        if (skillPath / "SKILL.md").exists():
                            targetPath = targetSourceDir / skillPath.name
                            if self._copySkill(skillPath, targetPath, f"{source.name}/{skillPath.name}"):
                                results["skills"] += 1
                results["sources"] += 1
            else:
                # 选择性安装特定技能
                for skillName in effectiveSkills:
                    skillPath = sourceSkillsDir / skillName
                    if skillPath.exists() and (skillPath / "SKILL.md").exists():
                        targetPath = targetSourceDir / skillName
                        if self._copySkill(skillPath, targetPath, f"{source.name}/{skillName}"):
                            results["skills"] += 1
                    else:
                        logger.warning(f"技能不存在 | source={source.name} skill={skillName}")
        
        logger.info(f"安装完成 | sources={results['sources']} skills={results['skills']}")
        return results
    
    def installToProject(
        self,
        projectPath: Path,
        sourceName: Optional[str] = None,
        skillNames: Optional[list[str]] = None,
        ignoreConfig: bool = False,
    ) -> dict:
        """
        安装技能到项目级目录
        
        Args:
            projectPath: 项目路径
            sourceName: 可选，只安装指定源
            skillNames: 可选，只安装指定技能
            ignoreConfig: 忽略 enabledSkills 配置
            
        Returns:
            安装结果统计
        """
        projectPath = Path(projectPath).expanduser().resolve()
        
        if not projectPath.exists():
            logger.error(f"项目路径不存在 | path={projectPath}")
            return {"success": False, "error": "项目路径不存在"}
        
        skillsDir = projectPath / ".cursor" / "skills"
        return self.install(
            targetDir=skillsDir,
            sourceName=sourceName,
            skillNames=skillNames,
            ignoreConfig=ignoreConfig,
        )
    
    def _writeMarker(self, directory: Path) -> None:
        """写入标记文件，表示该目录由本工具管理"""
        markerPath = directory / self.MARKER_FILE
        markerPath.write_text(f"Managed by cursor-skills\nSource: {self.baseDir}\n")
    
    def _isManaged(self, directory: Path) -> bool:
        """检查目录是否由本工具管理"""
        markerPath = directory / self.MARKER_FILE
        if not markerPath.exists():
            return False
        try:
            content = markerPath.read_text()
            return str(self.baseDir) in content
        except Exception:
            return False
    
    def _copySkill(self, source: Path, target: Path, displayName: str) -> bool:
        """复制技能目录"""
        try:
            if target.exists():
                # 目标已存在，先删除
                if target.is_symlink():
                    target.unlink()
                else:
                    shutil.rmtree(target)
                logger.debug(f"替换已存在的目录 | {displayName}")
            
            # 复制目录
            shutil.copytree(source, target)
            logger.info(f"复制技能 | {displayName}")
            return True
        except Exception as e:
            logger.error(f"复制技能失败 | {displayName} error={e}")
            return False
    
    def uninstall(
        self,
        targetDir: Optional[Path] = None,
        sourceName: Optional[str] = None,
    ) -> dict:
        """
        卸载技能
        
        通过检查标记文件识别需要移除的目录
        
        Args:
            targetDir: 目标目录（默认 ~/.cursor/skills/）
            sourceName: 可选，只卸载指定源的技能
            
        Returns:
            卸载结果统计
        """
        skillsDir = targetDir or self.DEFAULT_SKILLS_DIR
        skillsDir = Path(skillsDir).expanduser().resolve()
        
        results = {
            "success": True,
            "removed": 0,
            "kept": 0,
        }
        
        if not skillsDir.exists():
            logger.info("技能目录不存在，无需卸载")
            return results
        
        for item in skillsDir.iterdir():
            if not item.is_dir():
                continue
            
            # 检查是否由本工具管理
            if item.is_symlink():
                # 旧版软链接，检查是否指向本工具的 sources 目录
                try:
                    linkTarget = item.resolve()
                    sourcesDir = self.baseDir / "sources"
                    if str(linkTarget).startswith(str(sourcesDir)):
                        if sourceName and item.name != sourceName:
                            results["kept"] += 1
                            continue
                        item.unlink()
                        logger.info(f"移除软链接 | {item.name}")
                        results["removed"] += 1
                    else:
                        results["kept"] += 1
                except Exception:
                    results["kept"] += 1
                continue
            
            # 新版复制方式，检查标记文件
            if not self._isManaged(item):
                results["kept"] += 1
                continue
            
            # 如果指定了源名，检查是否匹配
            if sourceName and item.name != sourceName:
                results["kept"] += 1
                continue
            
            # 移除目录
            try:
                shutil.rmtree(item)
                logger.info(f"移除目录 | {item.name}")
                results["removed"] += 1
            except Exception as e:
                logger.error(f"移除目录失败 | {item.name} error={e}")
                results["kept"] += 1
        
        logger.info(f"卸载完成 | removed={results['removed']} kept={results['kept']}")
        return results
    
    def uninstallFromProject(
        self,
        projectPath: Path,
        sourceName: Optional[str] = None,
    ) -> dict:
        """
        从项目卸载技能
        
        Args:
            projectPath: 项目路径
            sourceName: 可选，只卸载指定源
            
        Returns:
            卸载结果统计
        """
        projectPath = Path(projectPath).expanduser().resolve()
        skillsDir = projectPath / ".cursor" / "skills"
        return self.uninstall(targetDir=skillsDir, sourceName=sourceName)
    
    def listInstalled(self, targetDir: Optional[Path] = None) -> list[dict]:
        """
        列出已安装的技能
        
        Args:
            targetDir: 目标目录（默认 ~/.cursor/skills/）
            
        Returns:
            已安装技能列表
        """
        skillsDir = targetDir or self.DEFAULT_SKILLS_DIR
        skillsDir = Path(skillsDir).expanduser().resolve()
        
        installed = []
        
        if not skillsDir.exists():
            return installed
        
        for sourceDir in skillsDir.iterdir():
            if not sourceDir.is_dir():
                continue
            
            sourceName = sourceDir.name
            isManaged = self._isManaged(sourceDir) if not sourceDir.is_symlink() else False
            
            # 如果是软链接，解析内容
            if sourceDir.is_symlink():
                try:
                    realPath = sourceDir.resolve()
                    sourcesDir = self.baseDir / "sources"
                    isManaged = str(realPath).startswith(str(sourcesDir))
                    
                    # 扫描软链接目标中的技能
                    for skillDir in realPath.iterdir():
                        if skillDir.is_dir() and not skillDir.name.startswith("."):
                            if (skillDir / "SKILL.md").exists():
                                installed.append({
                                    "name": skillDir.name,
                                    "source": sourceName,
                                    "path": str(skillDir),
                                    "managed": isManaged,
                                })
                except Exception:
                    pass
            else:
                # 扫描目录中的技能
                for skillDir in sourceDir.iterdir():
                    if skillDir.is_dir() and not skillDir.name.startswith("."):
                        if (skillDir / "SKILL.md").exists():
                            installed.append({
                                "name": skillDir.name,
                                "source": sourceName,
                                "path": str(skillDir),
                                "managed": isManaged,
                            })
        
        return installed
