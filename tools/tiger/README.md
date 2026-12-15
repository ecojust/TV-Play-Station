# 《卧虎寺 · 虎先锋》原画质 Android TV 包

适配 [anxiangsir 的原版网页引擎](https://github.com/anxiangsir/wukong-tiger-engine/tree/4714d5d8f0f1cdd241b60e2ab07b2b218b64dbc7)，固定提交 `4714d5d8f0f1cdd241b60e2ab07b2b218b64dbc7`。此为非官方同人游戏；原始资产、角色与音乐归游戏科学所有。公共仓库只包含适配器、固定原版校验表和打包工具，不包含该游戏的上游代码或资产。

## 生成电视包

1. 准备固定版本且你有权在电视上使用的**本地**完整工作副本：`assets/` 和 `assets-hq/` 都需是实际文件，不是 Git LFS 文本占位。该脚本不下载、不修改工作副本，也不会自动退回低画质。Toy 的 `local-games/wukong-tiger` 轻量目录不是适用输入。
2. 在该副本中，使用上游锁定的依赖文件准备本地 `node_modules`（上游采用 Bun，`bun install --frozen-lockfile --ignore-scripts`）。依赖固定为 Three.js 0.186.1 和 three-mesh-bvh 0.9.16；Basis 解码器来自本地 Three.js。
3. 在本仓库运行（Python 3.11+）：

   ```sh
   python3 tools/import-tiger.py \
     --source /path/to/authorized/wukong-tiger-engine \
     --output "$HOME/wukong-tiger-tv-hq.zip" \
     --confirm-local-rights
   ```

4. 将 ZIP 复制到电视，使用 TV Play Station 的「安装本地游戏包」。建议先生成到电脑本地磁盘（输出通过硬链接原子发布），再复制到 USB；不要将产物发布、提交或转交给未获授权的人。

ZIP 根目录包含 `index.html` 和 `tvpack.json`，使用 ZIP_STORED，素材逐字节保持原样。播放器默认使用完整高画质 `assets-hq/` 与原版共用资源；保留上游 KTX2/全分辨率贴图和原场景几何。这里的“原画质”指上游发布的最高画质，不是未编码的游戏科学工程源档。安装包须保留原版低画质目录中的共用素材，因此包大小超过 500 MB。应预留至少 1.5 GB 设备空间用于导入、解包及容器缓存。

## 控制

| 手柄 | 操作 |
| --- | --- |
| 左摇杆 / 右摇杆 | 移动 / 视角 |
| A / B | 开始或重试、战斗闪身 / 暂停、继续或从标题返回 |
| RT / LT | 轻棍 / 重棍 |
| LB / RB | 棍花 / 跳跃 |
| X / Y 或 R3 | 喝葫芦 / 锁定 |
| L3 | 疾跑 |
| 十字键 | 法术或菜单选择 |
| Start / Select | 暂停 / 帮助 |

应用优先用游戏手柄标准映射；电视遥控器 Back 由原生壳返回游戏库。游戏处理 A/B，不接管系统 Home。暂停界面有焦点指示。恢复以后保持原版战斗画面和音频。

## 兼容性

需要有正常的 Android System WebView、WebGL 2、支持高画质压缩纹理解码路径及足够的内存。Android 应用启用硬件加速不保证每台电视的 WebView 均提供可用 WebGL 2 或足够的 GPU 内存。壳的本地 HTTPS 内容服务须返回正确的 JavaScript / WASM MIME，支持本地 Blob Worker，并允许本地可信游戏不依赖触屏手势开启媒体；加载失败时不谎报已切换高清。

校验包含拒绝未拉取的 LFS 数据、固定依赖版本，以及使用隔离测试资源生成 ZIP 后查看根入口和文件原样。若未提供完整授权高清素材，不应把测试用原版低画质或模拟手柄结果说成电视高画质实测。
