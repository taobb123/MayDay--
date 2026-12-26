# 新机器复原说明

目标：在新机器上尽快恢复到可启动、可打开页面的运行环境。

本仓库提交的是运行环境材料，不包括曲库数据和音乐文件。

## 会随仓库带走的内容

- Python 版本记录：`.python-version`、`runtime.txt`（3.12.10）
- 锁定依赖：`requirements.txt`、`requirements.lock`
- 配置模板：`.env.example`
- 启动脚本：`start_show.bat`
- 一键复原：`setup.bat`
- 桌面快捷方式生成：`create_shortcut.bat`

## 不入库、需要另行处理的内容

- `db.sqlite3`：曲库、收藏、用户数据
- `media/`：专辑封面
- `venv/`：到新机器后按锁定依赖重建
- `.env`：本机路径配置，复原脚本会按模板生成
- 音乐文件目录：例如本机的 `F:\Music`

如果只拉代码、不拷贝数据库和媒体，项目仍能启动，但曲库和封面会是空的。

## 新机器步骤

1. 安装 Python 3.12.x，建议与本机一致：3.12.10。
2. 拉取本仓库。
3. 双击仓库根目录的 `setup.bat`，或 `Mayday\setup.bat`。
4. 按新机器实际情况修改 `Mayday\.env` 里的 `MUSIC_DIRECTORY`。
5. 如需恢复原曲库和封面，把原机器的 `Mayday\db.sqlite3` 和 `Mayday\media\` 拷到新机器对应位置。
6. 如需播放，把音乐文件放到 `.env` 所配置的目录；若盘符变化，还需要同步数据库中的歌曲路径。
7. 双击桌面快捷方式 **郑秀文 Show** 启动。

只想重新生成桌面快捷方式时，运行 `Mayday\create_shortcut.bat`。
