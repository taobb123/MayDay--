# 五月天音乐收藏系统

一个基于Django的五月天音乐收藏整理系统，支持文件扫描、音乐播放与歌单。

## 功能特性

- 🎵 **音乐扫描**：自动扫描 `D:\Music\五月天` 目录，提取音频文件元数据
- 🎶 **音乐播放**：内置音乐播放器，支持在线播放
- 📋 **歌单**：创建与管理歌单
- 🎨 **美观UI**：现代化的响应式界面设计

> **已废弃**：时间线 / 时间隧道功能模块（见 `产品经理/协作纪要/001-废弃时间线功能模块.md`）

## 技术架构

### 框架
- **Django 4.2+**：Web框架
- **Django REST Framework**：API框架

### 设计模式
- **接口编程**：使用抽象基类定义接口（`interfaces.py`）
- **组合优于继承**：使用对象组合实现功能复用
- **代理模式**：`MusicScannerProxy`、`MessageQueueProxy`
- **委托模式**：消息队列和扫描器的委托实现
- **分层技术**：清晰的接口层、实现层、数据层分离

### 组件
- **Kafka**（可选）：消息队列，支持异步任务处理
- **Mutagen**：音频文件元数据提取
- **Pillow**：图片处理

## 项目结构

```
Mayday/
├── mayday_project/          # Django项目配置
│   ├── settings.py          # 项目设置
│   ├── urls.py              # URL路由
│   └── ...
├── mayday_app/              # 主应用
│   ├── interfaces.py        # 抽象接口定义
│   ├── models.py            # 数据模型
│   ├── scanner.py           # 文件扫描模块（代理模式）
│   ├── messaging.py         # 消息队列模块（代理模式）
│   ├── views.py             # 视图
│   ├── serializers.py       # API序列化器
│   └── ...
├── templates/               # 前端模板
│   └── mayday_app/
│       ├── base.html
│       ├── index.html
│       └── album_detail.html
└── requirements.txt         # 依赖包
```

## 安装和运行

新机器请先阅读 [`RESTORE.md`](RESTORE.md)。推荐直接运行 `setup.bat`：它会创建虚拟环境、安装锁定依赖、生成 `.env`、执行迁移，并在桌面创建 **郑秀文 Show** 快捷方式。

### 1. 安装依赖

```bash
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.lock
```

### 2. 配置设置

复制 `.env.example` 为 `.env`，按本机路径修改：

```
MUSIC_DIRECTORY=F:\Music
```

数据库使用项目内 `db.sqlite3`。该文件和 `media/` 不入库，恢复原曲库时需要另行拷贝。

### 3. 数据库迁移

```bash
venv\Scripts\python.exe manage.py migrate
```

### 4. 创建超级用户（可选）

```bash
venv\Scripts\python.exe manage.py createsuperuser
```

### 5. 运行开发服务器

```bash
venv\Scripts\python.exe manage.py runserver
```

也可以双击 `start_show.bat`，或桌面快捷方式 **郑秀文 Show**。

访问 http://127.0.0.1:8000

## 使用说明

### 扫描音乐

1. 点击首页的"扫描音乐"按钮
2. 系统会自动扫描配置的音乐目录
3. 提取音频文件的元数据（标题、艺术家、专辑等）
4. 自动创建专辑和歌曲记录

### 播放音乐

在歌曲列表中点击"播放"按钮，底部会弹出音乐播放器。

### 管理后台

访问 http://127.0.0.1:8000/admin 可以：
- 管理专辑、歌曲、巡回演出、言论、图片
- 手动添加和编辑内容

## API接口

- `GET /api/albums/` - 获取专辑列表
- `GET /api/songs/` - 获取歌曲列表
- `POST /api/scan/` - 触发音乐扫描

## 设计模式说明

### 接口编程
所有核心功能都定义了接口（`interfaces.py`），实现类遵循接口契约，便于扩展和测试。

### 组合优于继承
- 避免深度继承层次，提高灵活性

### 代理模式
- `MusicScannerProxy`：为扫描器添加缓存功能
- `MessageQueueProxy`：根据配置选择Kafka或本地队列

### 委托模式
- 消息队列委托给Kafka或本地实现
- 扫描器委托给mutagen库处理不同格式

## 扩展性

系统设计支持轻松扩展：
- 添加新的音频格式支持：扩展 `MusicScanner` 的格式列表
- 替换消息队列：实现 `MessageQueueInterface` 接口

## 注意事项

1. **文件路径**：确保音乐目录路径正确配置
2. **Kafka**：默认禁用，如需使用请配置Kafka并设置 `KAFKA_ENABLED = True`
3. **媒体文件**：上传的图片和音频文件存储在 `media/` 目录

## 许可证

MIT License

