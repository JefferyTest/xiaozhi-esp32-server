本文档是开发类文档，如需部署小智服务端，[点击这里查看部署教程](../../README.md#%E9%83%A8%E7%BD%B2%E6%96%87%E6%A1%A3)

如需查看一体机数字人落地部署、Kiosk 全屏启动和系统环境配置，[点击这里查看一体机部署指南](../../docs/all-in-one-digital-human-setup.md)

如需查看唤醒词模型下载、运行时配置和详细使用说明，[点击这里查看唤醒词专题文档](../../docs/digital-human-wakeword.md)

# 项目介绍

digital-human 是独立的数字人测试模块，负责提供本地测试页面、前端交互资源、唤醒词运行时和事件桥能力，用于联调整个数字人交互链路。

# 快速启动

安装依赖：

```bash
pip install -r wakeword_runtime/requirements.txt
```

启动模块：

```bash
python start.py
```

# 访问地址

启动后可访问：

- 页面地址：http://127.0.0.1:8006/index.html
- 事件桥地址：ws://127.0.0.1:8006/wakeword-ws
- 健康检查：http://127.0.0.1:8006/health

# 目录说明

- `start.py`：模块启动入口
- `index.html`：数字人测试页面入口
- `wakeword_runtime`：本地唤醒词运行时与配置目录
- `js`、`css`：页面前端脚本与样式
- `images`、`resources`：页面资源文件

# 已有形象

| 目录（`resources/`） | 名称 | 说明 |
| --- | --- | --- |
| `hiyori_pro_zh` | hiyori（春日） | Live2D 官方样例，口型 + 动作最完整 |
| `natori_pro_zh` | natori（名取） | Live2D 官方样例（合作角色，禁止商用/修改） |
| `mark` | mark（马克君） | Live2D 官方样例，卡通儿童形象，2021 年发布，仅 Idle/Tap/FlickUp/FlickDown 四组动作 |

# 新增形象

1. 把模型包里的 `runtime` 目录放到 `resources/<目录名>/runtime/`，`*.model3.json` 必须在这一层；
2. 在 `js/live2d/live2d.js` 的 `LIVE2D_MODEL_FILES` 中加一行 `'<目录名>': '<文件>.model3.json'`；
3. 在 `index.html` 的 `#live2dModelSelect` 中加一个 `<option>`；
4. 如需单独调整口型参数、动作映射或显示大小，在 `live2d.js` 的 `modelConfig` 中加同名配置（支持 `mouthParam`、`mouthThresholds`、`mouthAmplitude`、`maxOpenY`、`mouthFormParam`、`motionMap`、`scale`、`offsetY`）。

只支持 Cubism 3/4 模型（`.moc3`），Cubism 2.1 的 `.moc` 不支持；导出的 moc3 版本过高时会加载失败，控制台报 `Unsupported moc3 version`。

# 素材授权

`resources/` 下的样例模型版权归 Live2D 株式会社所有，使用需遵守《无偿提供素材使用授权协议》与《Live2D Cubism 素材样本的使用授权要求》。一般用户及小规模事业者（年销售额 1000 万日元以下）可商用，但对外发布时必须标注：

> 本作品的角色在运用株式会社 Live2D 的著作物素材样本时依据了株式会社 Live2D 规定的协议。本作品完全根据制作者的自我裁量制作而成。

`natori_pro_zh` 属于合作角色，禁止商用、修改与分发。授权详情见 `resources/<目录名>/ReadMe.txt`。

# 相关文档

- 一体机部署指南：适用于 x86 设备整机落地部署、Kiosk 展示和开机自启动配置
	[../../docs/all-in-one-digital-human-setup.md](../../docs/all-in-one-digital-human-setup.md)
- 唤醒词专题文档：适用于唤醒词模型下载、运行时配置和本地调试说明
	[../../docs/digital-human-wakeword.md](../../docs/digital-human-wakeword.md)
