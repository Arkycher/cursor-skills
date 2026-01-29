"""
Cursor Skills CLI - 主入口
"""

import sys
from pathlib import Path
from typing import Optional

import typer
from loguru import logger
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.markdown import Markdown

from .core import ConfigManager, SourceManager, Installer
from .models import SourceType

# 配置 loguru
logger.remove()
logger.add(
    sys.stderr, 
    format="<dim>{time:HH:mm:ss}</dim> | <level>{level: <8}</level> | {message}",
    level="INFO"
)

# 创建控制台和 app
console = Console()
app = typer.Typer(
    name="cursor-skills",
    help="🎯 Cursor IDE 技能管理工具 - 统一管理和安装开发工作流技能",
    no_args_is_help=True,
)

# 子命令组
sourceApp = typer.Typer(help="📦 技能源管理")
skillApp = typer.Typer(help="🔧 技能管理")

app.add_typer(sourceApp, name="source")
app.add_typer(skillApp, name="skill")


def getManagers() -> tuple[ConfigManager, SourceManager, Installer]:
    """获取管理器实例"""
    import os
    
    # 优先使用环境变量 CURSOR_SKILLS_HOME
    if "CURSOR_SKILLS_HOME" in os.environ:
        baseDir = Path(os.environ["CURSOR_SKILLS_HOME"])
    else:
        # 否则使用包的安装目录（src/cursorSkills -> 项目根目录）
        baseDir = Path(__file__).parent.parent.parent
    
    configManager = ConfigManager(baseDir)
    sourceManager = SourceManager(configManager)
    installer = Installer(configManager, sourceManager)
    
    return configManager, sourceManager, installer


# ============== 主命令 ==============

@app.command()
def install(
    source: Optional[str] = typer.Option(None, "--source", "-s", help="只安装指定源"),
    skill: Optional[list[str]] = typer.Option(None, "--skill", "-k", help="只安装指定技能"),
    target: Optional[str] = typer.Option(None, "--target", "-t", help="安装到项目目录（默认全局 ~/.cursor/skills/）"),
    all: bool = typer.Option(False, "--all", "-a", help="忽略 enabledSkills 配置，安装全部技能"),
):
    """
    🚀 安装技能到 Cursor Skills 目录
    
    默认安装到用户全局目录 ~/.cursor/skills/，Cursor 会自动发现这些技能。
    根据 sources.yaml 中的 enabledSkills 配置决定安装哪些技能。
    
    示例:
        cursor-skills install                          # 按配置安装启用的技能
        cursor-skills install --all                    # 安装全部技能（忽略配置）
        cursor-skills install --source superpowers     # 只安装 superpowers 源
        cursor-skills install --skill brainstorming    # 只安装指定技能
        cursor-skills install --target ~/my-project    # 安装到项目级目录
    """
    _, sourceManager, installer = getManagers()
    
    if target:
        targetPath = Path(target).expanduser().resolve()
        displayPath = str(targetPath / ".cursor" / "skills")
    else:
        displayPath = str(installer.DEFAULT_SKILLS_DIR)
    
    console.print()
    console.print(Panel.fit(
        f"[bold cyan]安装技能到[/bold cyan] [white]{displayPath}[/white]",
        title="🚀 Cursor Skills",
        border_style="cyan"
    ))
    console.print()
    
    from rich.status import Status
    
    with Status("[bold cyan]正在安装技能...[/bold cyan]", console=console) as status:
        if target:
            result = installer.installToProject(
                projectPath=Path(target),
                sourceName=source,
                skillNames=list(skill) if skill else None,
                ignoreConfig=all,
            )
        else:
            result = installer.install(
                sourceName=source,
                skillNames=list(skill) if skill else None,
                ignoreConfig=all,
            )
    
    if result["success"]:
        console.print(f"[green]✓[/green] 安装完成！")
        console.print(f"  • 技能源: {result.get('sources', 0)} 个")
        console.print(f"  • 技能数: {result.get('skills', 0)} 个")
    else:
        console.print(f"[red]✗[/red] 安装失败: {result.get('error', '未知错误')}")
        raise typer.Exit(1)


@app.command()
def uninstall(
    source: Optional[str] = typer.Option(None, "--source", "-s", help="只卸载指定源的技能"),
    target: Optional[str] = typer.Option(None, "--target", "-t", help="从项目目录卸载（默认全局）"),
):
    """
    🗑️  卸载技能
    
    只会移除由本工具创建的软链接，其他文件不受影响。
    
    示例:
        cursor-skills uninstall                        # 从全局卸载所有技能
        cursor-skills uninstall --source superpowers   # 只卸载 superpowers 源的技能
        cursor-skills uninstall --target ~/my-project  # 从项目目录卸载
    """
    _, _, installer = getManagers()
    
    if target:
        targetPath = Path(target).expanduser().resolve()
        displayPath = str(targetPath / ".cursor" / "skills")
    else:
        displayPath = str(installer.DEFAULT_SKILLS_DIR)
    
    console.print()
    console.print(Panel.fit(
        f"[bold yellow]从[/bold yellow] [white]{displayPath}[/white] [bold yellow]卸载技能[/bold yellow]",
        title="🗑️  Cursor Skills",
        border_style="yellow"
    ))
    console.print()
    
    if target:
        result = installer.uninstallFromProject(Path(target), sourceName=source)
    else:
        result = installer.uninstall(sourceName=source)
    
    console.print(f"[green]✓[/green] 卸载完成！")
    console.print(f"  • 已移除: {result['removed']} 个")
    console.print(f"  • 保留: {result['kept']} 个（非本工具管理）")


@app.command()
def status():
    """
    📊 查看已安装的技能状态
    """
    _, _, installer = getManagers()
    
    console.print()
    console.print("[bold cyan]全局技能目录[/bold cyan]")
    console.print(f"[dim]{installer.DEFAULT_SKILLS_DIR}[/dim]")
    console.print()
    
    installed = installer.listInstalled()
    
    if not installed:
        console.print("[dim]没有已安装的技能[/dim]")
        return
    
    table = Table(title="📊 已安装技能", show_header=True, header_style="bold cyan")
    table.add_column("技能", style="white")
    table.add_column("来源", style="dim")
    table.add_column("管理", justify="center")
    table.add_column("状态", justify="center")
    
    for skill in installed:
        managed = "[green]●[/green] 本工具" if skill["managed"] else "[dim]○ 其他[/dim]"
        valid = "[green]✓[/green]" if skill["valid"] else "[yellow]?[/yellow]"
        
        table.add_row(
            skill["name"],
            skill["source"] or "[dim]-[/dim]",
            managed,
            valid,
        )
    
    console.print(table)
    console.print()
    console.print(f"[dim]共 {len(installed)} 个技能[/dim]")


@app.command()
def init():
    """
    🎉 初始化配置
    
    创建 sources.yaml 配置文件并显示当前配置状态。
    """
    configManager, _, installer = getManagers()
    
    console.print()
    console.print(Panel.fit(
        "[bold cyan]Cursor Skills 配置[/bold cyan]",
        title="🎉 初始化",
        border_style="cyan"
    ))
    console.print()
    
    # 显示路径信息
    console.print(f"[bold]配置目录:[/bold] {configManager.baseDir}")
    console.print(f"[bold]配置文件:[/bold] {configManager.configPath}")
    console.print(f"[bold]技能安装目录:[/bold] {installer.DEFAULT_SKILLS_DIR}")
    console.print()
    
    if configManager.configPath.exists():
        console.print(f"[green]✓[/green] 配置文件已存在")
        config = configManager.load()
        console.print(f"  • 技能源: {len(config.sources)} 个")
        console.print(f"  • 已启用: {len(config.getEnabledSources())} 个")
    else:
        console.print("[yellow]![/yellow] 配置文件不存在，正在创建...")
        configManager.load()  # 会自动创建默认配置
        console.print(f"[green]✓[/green] 配置文件已创建")


@app.command()
def update():
    """
    🔄 更新所有 Git 类型的技能源
    """
    _, sourceManager, _ = getManagers()
    
    console.print()
    console.print("[bold cyan]更新技能源...[/bold cyan]")
    console.print()
    
    results = sourceManager.updateAllSources()
    
    if not results:
        console.print("[dim]没有 Git 类型的技能源[/dim]")
        return
    
    for name, success in results.items():
        if success:
            console.print(f"[green]✓[/green] {name} 更新成功")
        else:
            console.print(f"[red]✗[/red] {name} 更新失败")


# ============== Source 子命令 ==============

@sourceApp.command("list")
def sourceList():
    """
    📋 列出所有技能源
    """
    configManager, _, _ = getManagers()
    config = configManager.load()
    
    console.print()
    
    if not config.sources:
        console.print("[dim]没有配置任何技能源[/dim]")
        console.print("[dim]使用 'cursor-skills source add' 添加[/dim]")
        return
    
    table = Table(title="📦 技能源列表", show_header=True, header_style="bold cyan")
    table.add_column("名称", style="white")
    table.add_column("类型", style="dim")
    table.add_column("状态", justify="center")
    table.add_column("路径/URL", style="dim", max_width=50)
    
    for source in config.sources:
        status = "[green]●[/green] 启用" if source.enabled else "[dim]○ 禁用[/dim]"
        
        if source.type == SourceType.GIT:
            pathInfo = source.repo or ""
        elif source.type == SourceType.SYMLINK:
            pathInfo = source.target or ""
        else:
            pathInfo = source.path or ""
        
        table.add_row(
            source.name,
            source.type.value,
            status,
            pathInfo
        )
    
    console.print(table)
    console.print()


@sourceApp.command("add")
def sourceAdd(
    name: str = typer.Argument(..., help="源名称"),
    sourceType: str = typer.Option("local", "--type", "-t", help="源类型: git/symlink/local"),
    repo: Optional[str] = typer.Option(None, "--repo", "-r", help="Git 仓库 URL"),
    branch: str = typer.Option("main", "--branch", "-b", help="Git 分支"),
    target: Optional[str] = typer.Option(None, "--target", help="软链接目标路径"),
    path: Optional[str] = typer.Option(None, "--path", "-p", help="技能目录路径"),
    noClone: bool = typer.Option(False, "--no-clone", help="不立即克隆 Git 仓库"),
):
    """
    ➕ 添加技能源
    
    示例:
        cursor-skills source add superpowers --type git --repo https://github.com/xxx/superpowers --path skills
        cursor-skills source add my-team --type symlink --target ~/work/team-skills
        cursor-skills source add local --type local
    """
    _, sourceManager, _ = getManagers()
    
    console.print()
    
    if sourceType == "git":
        if not repo:
            console.print("[red]✗[/red] Git 类型需要指定 --repo")
            raise typer.Exit(1)
        success = sourceManager.addGitSource(
            name=name,
            repo=repo,
            branch=branch,
            path=path or "skills",
            clone=not noClone,
        )
    elif sourceType == "symlink":
        if not target:
            console.print("[red]✗[/red] Symlink 类型需要指定 --target")
            raise typer.Exit(1)
        success = sourceManager.addSymlinkSource(
            name=name,
            target=target,
        )
    else:  # local
        success = sourceManager.addLocalSource(
            name=name,
            path=path,
        )
    
    if success:
        console.print(f"[green]✓[/green] 技能源 [bold]{name}[/bold] 添加成功")
    else:
        console.print(f"[red]✗[/red] 添加失败")
        raise typer.Exit(1)


@sourceApp.command("remove")
def sourceRemove(
    name: str = typer.Argument(..., help="源名称"),
    deleteFiles: bool = typer.Option(False, "--delete", "-d", help="同时删除关联的文件"),
):
    """
    ➖ 移除技能源
    """
    _, sourceManager, _ = getManagers()
    
    if deleteFiles:
        confirm = typer.confirm(f"确定要删除 '{name}' 及其所有文件吗？")
        if not confirm:
            raise typer.Exit()
    
    if sourceManager.removeSource(name, deleteFiles=deleteFiles):
        console.print(f"[green]✓[/green] 技能源 [bold]{name}[/bold] 已移除")
    else:
        console.print(f"[red]✗[/red] 移除失败")
        raise typer.Exit(1)


@sourceApp.command("enable")
def sourceEnable(
    name: str = typer.Argument(..., help="源名称"),
):
    """
    ✅ 启用技能源
    """
    configManager, _, _ = getManagers()
    
    if configManager.enableSource(name, True):
        console.print(f"[green]✓[/green] 技能源 [bold]{name}[/bold] 已启用")
    else:
        console.print(f"[red]✗[/red] 启用失败")
        raise typer.Exit(1)


@sourceApp.command("disable")
def sourceDisable(
    name: str = typer.Argument(..., help="源名称"),
):
    """
    ⏸️  禁用技能源
    """
    configManager, _, _ = getManagers()
    
    if configManager.enableSource(name, False):
        console.print(f"[yellow]○[/yellow] 技能源 [bold]{name}[/bold] 已禁用")
    else:
        console.print(f"[red]✗[/red] 禁用失败")
        raise typer.Exit(1)


@sourceApp.command("update")
def sourceUpdate(
    name: Optional[str] = typer.Argument(None, help="源名称（不指定则更新所有）"),
):
    """
    🔄 更新技能源（Git 类型）
    """
    _, sourceManager, _ = getManagers()
    
    console.print()
    
    if name:
        if sourceManager.updateSource(name):
            console.print(f"[green]✓[/green] 技能源 [bold]{name}[/bold] 更新成功")
        else:
            console.print(f"[red]✗[/red] 更新失败")
            raise typer.Exit(1)
    else:
        results = sourceManager.updateAllSources()
        if not results:
            console.print("[dim]没有 Git 类型的技能源[/dim]")
            return
        
        for sourceName, success in results.items():
            if success:
                console.print(f"[green]✓[/green] {sourceName} 更新成功")
            else:
                console.print(f"[red]✗[/red] {sourceName} 更新失败")


@sourceApp.command("info")
def sourceInfo(
    name: str = typer.Argument(..., help="源名称"),
):
    """
    ℹ️  查看技能源详情
    """
    configManager, sourceManager, _ = getManagers()
    
    config = configManager.load()
    source = config.getSource(name)
    
    if not source:
        console.print(f"[red]✗[/red] 技能源不存在: {name}")
        raise typer.Exit(1)
    
    console.print()
    console.print(Panel.fit(
        f"[bold]{source.name}[/bold]\n"
        f"[dim]类型: {source.type.value}[/dim]",
        title="ℹ️  技能源详情",
        border_style="cyan"
    ))
    
    # 基本信息
    console.print(f"[bold]状态:[/bold] {'[green]启用[/green]' if source.enabled else '[dim]禁用[/dim]'}")
    
    if source.type.value == "git":
        console.print(f"[bold]仓库:[/bold] {source.repo}")
        console.print(f"[bold]分支:[/bold] {source.branch}")
    
    console.print(f"[bold]技能路径:[/bold] {source.path}")
    
    # 本地路径
    skillsDir = source.getSkillsDir(configManager.baseDir)
    console.print(f"[bold]本地目录:[/bold] {skillsDir}")
    console.print(f"[bold]目录存在:[/bold] {'是' if skillsDir.exists() else '[red]否[/red]'}")
    
    # 启用的技能
    enabledList = configManager.getEnabledSkillsForSource(name)
    if enabledList == ["all"]:
        console.print(f"[bold]启用技能:[/bold] 全部")
    elif enabledList == []:
        console.print(f"[bold]启用技能:[/bold] [dim]无（已禁用全部）[/dim]")
    else:
        console.print(f"[bold]启用技能:[/bold] {', '.join(enabledList)}")
    
    # 技能列表
    if skillsDir.exists():
        skills = sourceManager.listSkills(name)
        console.print()
        console.print(f"[bold]包含技能 ({len(skills)} 个):[/bold]")
        for skill in skills:
            status = "[green]●[/green]" if skill.enabled else "[dim]○[/dim]"
            console.print(f"  {status} {skill.name}")


# ============== Skill 子命令 ==============

@skillApp.command("list")
def skillList(
    source: Optional[str] = typer.Option(None, "--source", "-s", help="只显示指定源的技能"),
    showAll: bool = typer.Option(False, "--all", "-a", help="显示所有技能（包括禁用的）"),
):
    """
    📋 列出所有技能
    """
    _, sourceManager, _ = getManagers()
    
    skills = sourceManager.listSkills(source)
    
    if not showAll:
        skills = [s for s in skills if s.enabled]
    
    console.print()
    
    if not skills:
        console.print("[dim]没有找到技能[/dim]")
        return
    
    table = Table(title="🔧 技能列表", show_header=True, header_style="bold cyan")
    table.add_column("技能名称", style="white")
    table.add_column("所属源", style="dim")
    table.add_column("状态", justify="center")
    table.add_column("描述", style="dim", max_width=40)
    
    for skill in skills:
        status = "[green]●[/green]" if skill.enabled else "[dim]○[/dim]"
        description = skill.description or "[dim]无描述[/dim]"
        
        table.add_row(
            skill.name,
            skill.sourceName,
            status,
            description
        )
    
    console.print(table)
    console.print()
    console.print(f"[dim]共 {len(skills)} 个技能[/dim]")


@skillApp.command("search")
def skillSearch(
    keyword: str = typer.Argument(..., help="搜索关键词"),
):
    """
    🔍 搜索技能
    """
    _, sourceManager, _ = getManagers()
    
    skills = sourceManager.searchSkills(keyword)
    
    console.print()
    
    if not skills:
        console.print(f"[dim]没有找到匹配 '{keyword}' 的技能[/dim]")
        return
    
    console.print(f"[bold]搜索结果: {len(skills)} 个匹配[/bold]")
    console.print()
    
    for skill in skills:
        console.print(f"[cyan]●[/cyan] [bold]{skill.name}[/bold] [dim]({skill.sourceName})[/dim]")
        if skill.description:
            console.print(f"  {skill.description}")


@skillApp.command("info")
def skillInfo(
    name: str = typer.Argument(..., help="技能名称"),
    source: Optional[str] = typer.Option(None, "--source", "-s", help="指定源"),
):
    """
    ℹ️  查看技能详情
    """
    _, sourceManager, _ = getManagers()
    
    skill = sourceManager.getSkillInfo(name, source)
    
    if not skill:
        console.print(f"[red]✗[/red] 未找到技能: {name}")
        raise typer.Exit(1)
    
    console.print()
    console.print(Panel.fit(
        f"[bold]{skill.name}[/bold]\n"
        f"[dim]源: {skill.sourceName}[/dim]",
        title="ℹ️  技能详情",
        border_style="cyan"
    ))
    
    console.print(f"路径: {skill.path}")
    console.print(f"状态: {'启用' if skill.enabled else '禁用'}")
    
    if skill.hasSkillFile():
        console.print()
        console.print("[bold]SKILL.md 内容:[/bold]")
        console.print()
        
        content = skill.skillFile.read_text(encoding="utf-8")
        # 限制显示长度
        if len(content) > 2000:
            content = content[:2000] + "\n\n[dim]... (内容已截断)[/dim]"
        
        console.print(Markdown(content))
    else:
        console.print("[dim]没有 SKILL.md 文件[/dim]")


@skillApp.command("enable")
def skillEnable(
    skill: str = typer.Argument(..., help="技能标识：source/skill 或 --all 启用源全部"),
    all: bool = typer.Option(False, "--all", "-a", help="启用源的全部技能"),
):
    """
    ✅ 启用技能
    
    示例:
        cursor-skills skill enable superpowers/brainstorming
        cursor-skills skill enable superpowers --all
    """
    configManager, _, _ = getManagers()
    
    console.print()
    
    if all or "/" not in skill:
        # 启用源的全部技能
        sourceName = skill.split("/")[0] if "/" in skill else skill
        if configManager.enableSkill(sourceName, "all"):
            console.print(f"[green]✓[/green] 已启用 [bold]{sourceName}[/bold] 的全部技能")
        else:
            console.print(f"[red]✗[/red] 启用失败")
            raise typer.Exit(1)
    else:
        # 启用单个技能
        parts = skill.split("/", 1)
        if len(parts) != 2:
            console.print("[red]✗[/red] 格式错误，请使用 source/skill 格式")
            raise typer.Exit(1)
        
        sourceName, skillName = parts
        if configManager.enableSkill(sourceName, skillName):
            console.print(f"[green]✓[/green] 已启用技能 [bold]{sourceName}/{skillName}[/bold]")
        else:
            console.print(f"[red]✗[/red] 启用失败")
            raise typer.Exit(1)


@skillApp.command("disable")
def skillDisable(
    skill: str = typer.Argument(..., help="技能标识：source/skill 或 --all 禁用源全部"),
    all: bool = typer.Option(False, "--all", "-a", help="禁用源的全部技能"),
):
    """
    ⏸️  禁用技能
    
    示例:
        cursor-skills skill disable anthropic-skills/pdf
        cursor-skills skill disable anthropic-skills --all
    """
    configManager, _, _ = getManagers()
    
    console.print()
    
    if all or "/" not in skill:
        # 禁用源的全部技能
        sourceName = skill.split("/")[0] if "/" in skill else skill
        if configManager.disableSkill(sourceName, "all"):
            console.print(f"[yellow]○[/yellow] 已禁用 [bold]{sourceName}[/bold] 的全部技能")
        else:
            console.print(f"[red]✗[/red] 禁用失败")
            raise typer.Exit(1)
    else:
        # 禁用单个技能
        parts = skill.split("/", 1)
        if len(parts) != 2:
            console.print("[red]✗[/red] 格式错误，请使用 source/skill 格式")
            raise typer.Exit(1)
        
        sourceName, skillName = parts
        if configManager.disableSkill(sourceName, skillName):
            console.print(f"[yellow]○[/yellow] 已禁用技能 [bold]{sourceName}/{skillName}[/bold]")
        else:
            console.print(f"[red]✗[/red] 禁用失败")
            raise typer.Exit(1)


# ============== 版本信息 ==============

def versionCallback(value: bool):
    if value:
        from . import __version__
        console.print(f"cursor-skills v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None, "--version", "-v",
        callback=versionCallback,
        is_eager=True,
        help="显示版本信息"
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-V",
        help="显示详细日志"
    ),
):
    """
    🎯 Cursor Skills - Cursor IDE 技能管理工具
    
    统一管理和安装开发工作流技能到 Cursor IDE 项目
    """
    if verbose:
        logger.remove()
        logger.add(
            sys.stderr,
            format="<dim>{time:HH:mm:ss}</dim> | <level>{level: <8}</level> | <cyan>{function}</cyan> | {message}",
            level="DEBUG"
        )


if __name__ == "__main__":
    app()
