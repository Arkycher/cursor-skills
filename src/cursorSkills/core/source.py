"""
技能源管理器
"""

import subprocess
import shutil
from pathlib import Path
from typing import Optional

from loguru import logger

from ..models import SourceConfig, SourceType, SkillInfo
from .config import ConfigManager


class SourceManager:
    """技能源管理器 - 负责技能源的增删改查"""
    
    def __init__(self, configManager: ConfigManager):
        self.configManager = configManager
        self.baseDir = configManager.baseDir
    
    def addGitSource(
        self, 
        name: str, 
        repo: str, 
        branch: str = "main",
        path: str = "skills",
        clone: bool = True
    ) -> bool:
        """
        添加 Git 类型的技能源
        
        Args:
            name: 源名称
            repo: Git 仓库 URL
            branch: Git 分支
            path: 仓库内的技能目录路径
            clone: 是否立即克隆仓库
            
        Returns:
            是否成功
        """
        source = SourceConfig(
            name=name,
            type=SourceType.GIT,
            repo=repo,
            branch=branch,
            path=path,
            enabled=True,
        )
        
        if not self.configManager.addSource(source):
            return False
        
        if clone:
            return self.cloneSource(name)
        
        return True
    
    def addSymlinkSource(
        self,
        name: str,
        target: str,
    ) -> bool:
        """
        添加软链接类型的技能源
        
        Args:
            name: 源名称
            target: 目标目录路径
            
        Returns:
            是否成功
        """
        targetPath = Path(target).expanduser().resolve()
        
        if not targetPath.exists():
            logger.error(f"目标路径不存在 | path={targetPath}")
            return False
        
        source = SourceConfig(
            name=name,
            type=SourceType.SYMLINK,
            target=str(targetPath),
            enabled=True,
        )
        
        if not self.configManager.addSource(source):
            return False
        
        # 创建软链接
        linkPath = self.baseDir / "sources" / name
        linkPath.parent.mkdir(parents=True, exist_ok=True)
        
        if linkPath.exists() or linkPath.is_symlink():
            linkPath.unlink()
        
        linkPath.symlink_to(targetPath)
        logger.info(f"创建软链接 | {linkPath} -> {targetPath}")
        
        return True
    
    def addLocalSource(
        self,
        name: str,
        path: Optional[str] = None,
    ) -> bool:
        """
        添加本地类型的技能源
        
        Args:
            name: 源名称
            path: 本地目录路径（相对于项目根目录）
            
        Returns:
            是否成功
        """
        localPath = path or f"sources/{name}"
        
        source = SourceConfig(
            name=name,
            type=SourceType.LOCAL,
            path=localPath,
            enabled=True,
        )
        
        if not self.configManager.addSource(source):
            return False
        
        # 创建目录
        fullPath = self.baseDir / localPath
        fullPath.mkdir(parents=True, exist_ok=True)
        logger.info(f"创建本地目录 | path={fullPath}")
        
        return True
    
    def removeSource(self, name: str, deleteFiles: bool = False) -> bool:
        """
        移除技能源
        
        Args:
            name: 源名称
            deleteFiles: 是否删除关联的文件/目录
            
        Returns:
            是否成功
        """
        config = self.configManager.load()
        source = config.getSource(name)
        
        if not source:
            logger.error(f"技能源不存在 | name={name}")
            return False
        
        if deleteFiles:
            localDir = source.getLocalDir(self.baseDir)
            if localDir.exists():
                if localDir.is_symlink():
                    localDir.unlink()
                    logger.info(f"删除软链接 | path={localDir}")
                else:
                    shutil.rmtree(localDir)
                    logger.info(f"删除目录 | path={localDir}")
        
        return self.configManager.removeSource(name)
    
    def cloneSource(self, name: str) -> bool:
        """
        克隆 Git 源
        
        Args:
            name: 源名称
            
        Returns:
            是否成功
        """
        config = self.configManager.load()
        source = config.getSource(name)
        
        if not source:
            logger.error(f"技能源不存在 | name={name}")
            return False
        
        if source.type != SourceType.GIT:
            logger.error(f"非 Git 类型源无法克隆 | name={name} type={source.type}")
            return False
        
        if not source.repo:
            logger.error(f"Git 仓库 URL 未配置 | name={name}")
            return False
        
        cloneDir = source.getLocalDir(self.baseDir)
        cloneDir.parent.mkdir(parents=True, exist_ok=True)
        
        if cloneDir.exists():
            logger.info(f"目录已存在，执行 pull | path={cloneDir}")
            return self.updateSource(name)
        
        logger.info(f"克隆仓库 | repo={source.repo} branch={source.branch}")
        
        try:
            subprocess.run(
                ["git", "clone", "-b", source.branch or "main", "--depth", "1", source.repo, str(cloneDir)],
                check=True,
                capture_output=True,
                text=True
            )
            logger.info(f"克隆成功 | path={cloneDir}")
            
            # 验证技能源
            self._validateSource(name)
            
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"克隆失败 | error={e.stderr}")
            return False
    
    def _validateSource(self, name: str) -> None:
        """
        验证技能源是否包含有效技能
        
        Args:
            name: 源名称
        """
        config = self.configManager.load()
        source = config.getSource(name)
        
        if not source:
            return
        
        skillsDir = source.getSkillsDir(self.baseDir)
        
        if not skillsDir.exists():
            logger.warning(f"技能目录不存在 | source={name} path={skillsDir}")
            return
        
        # 统计有效技能
        validSkills = []
        for item in skillsDir.iterdir():
            if item.is_dir() and not item.name.startswith("."):
                if (item / "SKILL.md").exists():
                    validSkills.append(item.name)
        
        if validSkills:
            logger.info(f"发现 {len(validSkills)} 个有效技能 | source={name}")
        else:
            logger.warning(f"未发现有效技能（缺少 SKILL.md）| source={name} path={skillsDir}")
    
    def updateSource(self, name: str) -> bool:
        """
        更新 Git 源（执行 git pull）
        
        Args:
            name: 源名称
            
        Returns:
            是否成功
        """
        config = self.configManager.load()
        source = config.getSource(name)
        
        if not source:
            logger.error(f"技能源不存在 | name={name}")
            return False
        
        if source.type != SourceType.GIT:
            logger.warning(f"非 Git 类型源无法更新 | name={name} type={source.type}")
            return False
        
        repoDir = source.getLocalDir(self.baseDir)
        
        if not repoDir.exists():
            logger.info(f"目录不存在，执行克隆 | name={name}")
            return self.cloneSource(name)
        
        logger.info(f"更新仓库 | path={repoDir}")
        
        try:
            subprocess.run(
                ["git", "pull"],
                cwd=str(repoDir),
                check=True,
                capture_output=True,
                text=True
            )
            logger.info(f"更新成功 | name={name}")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"更新失败 | error={e.stderr}")
            return False
    
    def updateAllSources(self) -> dict[str, bool]:
        """
        更新所有 Git 源
        
        Returns:
            各源的更新结果
        """
        config = self.configManager.load()
        results = {}
        
        for source in config.sources:
            if source.type == SourceType.GIT:
                results[source.name] = self.updateSource(source.name)
        
        return results
    
    def listSkills(self, sourceName: Optional[str] = None) -> list[SkillInfo]:
        """
        列出所有技能
        
        Args:
            sourceName: 可选，只列出指定源的技能
            
        Returns:
            技能信息列表
        """
        config = self.configManager.load()
        skills = []
        
        sources = [config.getSource(sourceName)] if sourceName else config.sources
        sources = [s for s in sources if s is not None]
        
        for source in sources:
            if not source.enabled:
                continue
            
            skillsDir = source.getSkillsDir(self.baseDir)
            
            if not skillsDir.exists():
                logger.debug(f"技能目录不存在 | source={source.name} path={skillsDir}")
                continue
            
            # 检查是否为软链接
            if source.type == SourceType.SYMLINK:
                actualDir = Path(source.target).expanduser() if source.target else skillsDir
            else:
                actualDir = skillsDir
            
            if not actualDir.exists():
                continue
            
            # 遍历技能目录
            for itemPath in actualDir.iterdir():
                # 跳过非目录、隐藏目录
                if not itemPath.is_dir() or itemPath.name.startswith("."):
                    continue
                
                # 必须包含 SKILL.md 才是有效技能
                skillFile = itemPath / "SKILL.md"
                if not skillFile.exists():
                    continue
                
                # 读取描述
                description = None
                try:
                    content = skillFile.read_text(encoding="utf-8")
                    description = self._extractDescription(content)
                except Exception:
                    pass
                
                # 检查是否启用
                enabledList = config.enabledSkills.get(source.name, ["all"])
                isEnabled = "all" in enabledList or itemPath.name in enabledList
                
                skills.append(SkillInfo(
                    name=itemPath.name,
                    sourceName=source.name,
                    path=itemPath,
                    description=description,
                    enabled=isEnabled,
                ))
        
        return skills
    
    def searchSkills(self, keyword: str) -> list[SkillInfo]:
        """
        搜索技能
        
        Args:
            keyword: 搜索关键词
            
        Returns:
            匹配的技能列表
        """
        allSkills = self.listSkills()
        keyword = keyword.lower()
        
        return [
            skill for skill in allSkills
            if keyword in skill.name.lower() or 
               (skill.description and keyword in skill.description.lower())
        ]
    
    def getSkillInfo(self, skillName: str, sourceName: Optional[str] = None) -> Optional[SkillInfo]:
        """
        获取技能详情
        
        Args:
            skillName: 技能名称
            sourceName: 可选，指定源名称
            
        Returns:
            技能信息，未找到返回 None
        """
        skills = self.listSkills(sourceName)
        
        for skill in skills:
            if skill.name == skillName:
                return skill
        
        return None
    
    def _extractDescription(self, content: str) -> Optional[str]:
        """
        从 SKILL.md 内容中提取描述
        
        优先级：
        1. frontmatter 中的 description 字段
        2. 第一个 # 标题
        
        Args:
            content: SKILL.md 文件内容
            
        Returns:
            描述文本
        """
        lines = content.split("\n")
        
        # 检查是否有 frontmatter
        if lines and lines[0].strip() == "---":
            inFrontmatter = True
            for i, line in enumerate(lines[1:], 1):
                if line.strip() == "---":
                    # frontmatter 结束
                    break
                
                # 查找 description 字段
                if line.startswith("description:"):
                    # 处理单行 description
                    desc = line[12:].strip()
                    if desc.startswith('"') and desc.endswith('"'):
                        desc = desc[1:-1]
                    elif desc.startswith("'") and desc.endswith("'"):
                        desc = desc[1:-1]
                    if desc:
                        return desc
        
        # 回退：从标题提取
        for line in lines:
            if line.startswith("# "):
                return line[2:].strip()
        
        return None