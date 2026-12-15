# TV Play Station

## 桌面试用版（Windows / macOS）

Android TV 跑原版吃力时，可以试用新的 [Tauri 2 桌面客户端](desktop/)。它在 Windows 用 WebView2，在 macOS 用 WKWebView，没有把原游戏改写成原生引擎。是否能稳定运行原画质取决于电脑、系统 WebView 及 WebGL 2，尤其要实测虎先锋。

1. 在 [GitHub Actions](https://github.com/ecojust/TV-Play-Station/actions/workflows/build-desktop.yml) 打开成功的构建。Windows x64 选择 NSIS 安装器，macOS 按芯片选择 Apple 芯片（arm64）或 Intel（x64）的 DMG。预览版未做发行签名与公证。
2. 直接使用已有的 `wukong-tiger-tv-original.zip` 和 `3d-fps-tv-original.zip`，没有就运行下方的批量打包命令。安装器不带游戏素材。
3. 在客户端按游戏分别点「导入 ZIP」，再点「启动游戏」。导入会写到应用本地数据目录，不解压原 ZIP 到项目或上传文件。可关闭游戏窗口回库。游戏内复用手柄适配，请用系统已识别并能暴露标准映射的手柄。
4. 首版未做浏览器游戏存档迁移或云同步。游戏资源会保留；游戏窗口的本地地址每次启动变化，不保证网页游戏的设置或存档跨启动保留。

本地开发需 Rust、Node.js 和 [Tauri 平台依赖](https://v2.tauri.app/start/prerequisites/)：

```sh
cd desktop
npx --yes --package @tauri-apps/cli@2.13.1 -- tauri dev
```

无 WebView 也可以测试导入和本地资源服务：
`cargo test --manifest-path desktop/src-tauri/Cargo.toml --locked --no-default-features`。


Android TV / Google TV 横屏游戏库。使用 **Android 原生手柄接入 + 硬件加速 WebView**，运行两款游戏原有的网页引擎。默认 APK 不含游戏素材，不访问互联网；在电视上导入你有权使用的本地原画质 ZIP，就能从库里启动。不依赖 B 站或 Toy 的 50 MB 上限。

| 游戏 | 本地原版包 | 电视控制 |
| --- | --- | --- |
| 黑神话：悟空 · 虎先锋（网页同人版） | [虎先锋导入说明](tools/tiger/README.md)，需要完整原版源码和高清 LFS 资源；不以低画质替代 | 双摇杆、战斗按键；菜单方向键移动焦点，A 确认，B 返回 |
| IRONLINE | [IRONLINE 导入说明](tools/ironline/README.md)，需要固定版本的完整原始运行资源和可合法本地使用的动画 | 左摇杆移动，右摇杆转视角，触发器执行游戏操作；支持菜单高亮与返回 |

## 安装

1. Android 8.0 或更新的电视/盒子，配备支持 WebGL 2 的系统 WebView。先安装 APK：
   `adb install -r out/TV-Play-Station-debug.apk`（电视已开启并连接 ADB 时），或用电视的应用安装器打开 APK。
2. 进入「检查电视 WebGL 与手柄」：先确认显示 WebGL 2 可用，拨动双摇杆和触发器，确认读数独立变化。遥控器返回键回库。
3. 用下面的统一脚本从你有权使用的本地原版生成 TV ZIP，复制到电视能访问的位置，在游戏卡片选「导入本地原版 ZIP」。电视无内置文档选择器时，壳会尝试系统的通用选文件入口；两者都没有，就需要安装支持该入口的电视文件管理器。资源包展开可能需要数百 MB 至数 GB 的可用空间。
4. 进入游戏，用手柄操作。遥控器返回键回库。更新游戏只需替换资源包，不需要重新装 APK；导入校验失败不会覆盖原安装。

## 游戏打包

### 一次打包所有游戏

先把完整原版准备在同一个父目录，两个子目录名分别为 `wukong-tiger-engine/` 和 `3d-fps/`。在本仓库根目录运行：

```sh
python3 tools/package_game.py all --source-root "/path/to/originals" --confirm-local-rights
```

默认得到 `out/wukong-tiger-tv-original.zip` 和 `out/3d-fps-tv-original.zip`，分别在电视库对应卡片导入，不需要再把两个包套到一个 ZIP 里。可用 `--output-dir` 换输出目录；原版分开放时，用 `--wukong-source` 与 `--ironline-source` 分别提供路径（可替代 `--source-root`）。两包均通过校验后才输出，不覆盖已有成品。

### 单独打包一款

每次选择一款，脚本检查本地原版并生成一个以 `index.html`、`tvpack.json` 为根入口的 ZIP。不要再套一层文件夹，也不要解压后导入。

```sh
# 虎先锋，默认输出 out/wukong-tiger-tv-original.zip
python3 tools/package_game.py wukong-tiger --source "/path/to/authorized/wukong-tiger-engine" --confirm-local-rights

# IRONLINE，默认输出 out/3d-fps-tv-original.zip
python3 tools/package_game.py 3d-fps --source "/path/to/authorized/3d-fps" --confirm-local-rights
```

可传 `--output "/path/to/game.zip"` 改路径。原版依赖和固定版本见上表链接。脚本不会下载游戏素材、替换原版或转换模型贴图，缺文件直接报错。建议先输出到电脑本地磁盘，再把 ZIP 复制到电视；在应用里选相应游戏的「导入本地原版 ZIP」。

## 构建和验证

安装 JDK 17/21、Android SDK Platform 35、Build Tools 35.0.0。可用 Android Studio（Gradle 8.13），也可运行下列不下载依赖的方式：

```sh
export JAVA_HOME=/path/to/jdk
export ANDROID_HOME=/path/to/android-sdk
bash tools/build-debug.sh
bash tools/test-host.sh
```

APK 在 `out/TV-Play-Station-debug.apk`。本地调试签名留在 `out/debug.keystore`；不要提交签名密钥、游戏 ZIP 或 APK 到版本控制。游戏资源的原版指纹、原始分辨率以及所需授权详见对应导入器。运行安全和手柄约定见 [AGENTS.md](AGENTS.md)。

## 真机验收

APK 构建／签名检查及桌面浏览器通过，不等于电视 GPU、内存和实体手柄已验证。使用真实电视和原画质包逐款核验：WebGL 2、首次加载、持续帧率、声音、双摇杆四轴和扳机、菜单高亮、按键放开、拔插设备、切后台、暂停返回。虎先锋原版高清包可超过 500 MB；较弱电视即使能开 WebGL 2，也可能没有足够内存。

## GitHub Actions

提交或合并到默认分支 `master`、向该分支发起 PR，或手动运行 [Build Android TV APK](https://github.com/ecojust/TV-Play-Station/actions/workflows/build-tv-apk.yml)，会自动测试、编译并核验电视启动入口与签名。通过后在该次运行的 **Artifacts → TV-Play-Station-debug** 下载 APK 及 SHA-256 校验文件。构建不生成公开 Release，也不包含上游游戏资源。

Actions 生成的是测试包，默认每次使用临时调试签名，不能直接覆盖签名不同的旧 APK。想保留电视上已导入的游戏与设置，宜在本机复用同一个调试密钥构建（见 `TV_DEBUG_KEYSTORE`），不要为换签名直接卸载现有应用。

## 许可证

本仓库自有的 TV 壳、适配代码和工具按 [MIT](LICENSE) 授权。原游戏代码、模型、贴图、音频与第三方依赖仍按各自上游许可证或权利人授权使用；MIT 不授予这些素材的再分发权。
