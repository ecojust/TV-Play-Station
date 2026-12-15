# IRONLINE · Android TV 原画质本地导入

TV 壳不带 IRONLINE 的模型、贴图或动画，仓库只维护安装脚本和输入适配。下面的 ZIP 只供你自己在有合法素材使用权的设备上构建和导入，请勿把输出 ZIP、Fab 原始编辑包或其派生动画推到公开仓库。

## 准备和导入

1. 在自己的电脑准备作者仓库 [cktang88/3d-fps](https://github.com/cktang88/3d-fps/tree/ad05d6e3513b5a8def704a288629d8474de1e676) 固定提交 `ad05d6e3513b5a8def704a288629d8474de1e676` 的完整原版，含你有权使用的 `public/assets/anims/fp_rifle_anims.json` 等全部运行资源。Toy 的轻量 ZIP 和省略 Fab 动画的 Git 镜像都不是完整原版，脚本会拒绝。无需安装作者额外的离线制作素材 ZIP。
2. 需要 Python 3.9+、Node.js 24/npm、GNU `patch`。在本目录运行（以你的路径为准；首次构建 npm 会按原版 lockfile 拉取依赖，禁用安装脚本）：

   ```sh
   python3 build-pack.py "/path/to/original-3d-fps" "/path/to/ironline-tv-original.zip" --confirm-rights
   ```

   可加 `--check-only` 先验证 409 个输入文件，不安装依赖。脚本不改原版、不联网拉取游戏素材、不覆盖已有 ZIP；311 个原始运行文件逐文件验证，原始高质量材质、几何、动画与渲染默认设置均未降级。ZIP 是无损归档。
3. 电视安装 TV 壳后，在壳里选择上述 ZIP。包根是 `index.html`，`tvpack.json` 的 ID 是 `3d-fps`、质量标记为 `original`。进入游戏后，运行数据从本地包读取。Android WebView 的 GPU/WebGL 支持和实际帧率依电视型号、驱动及 WebView 版本而定。

## 手柄

- 菜单：方向键或任一摇杆移动焦点，A 确认；B 在子菜单返回、在暂停页继续、在主菜单返回 TV 游戏库。
- 游戏：左摇杆移动、右摇杆转视角，A 跳，X 换弹，Y 换武器，LT 瞄准，RT 射击，LB 互动，RB 加速，按右摇杆蹲；B 或菜单键暂停。断开控制器、应用失焦、切后台时清除按住的输入。
- TV 壳提供 Android 标准手柄输入，因此不依赖鼠标锁定。单独在浏览器运行也可以用标准映射手柄，或保留原有键盘鼠标。

## 验证

构建器保留了上游 MIT 许可证和所有原版运行时资产。未上传原版资源，Android TV 真机、实际手柄以及电视 WebView GPU 行为仍需设备上确认。
