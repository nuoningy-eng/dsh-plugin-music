# DSH 我的音乐

Windows 桌面上的个人音乐插件。以 QQ 音乐为当前音源，通过 FeelUOwn 和 libmpv 播放。支持歌词、评论、播放队列、红心、自建歌单和按个人偏好编排的私选。项目与 QQ 音乐、FeelUOwn 无官方关联。

## 安装依赖

| 组件 | 用途和缺失时的影响 | 获取与许可 |
| --- | --- | --- |
| Windows x64、PowerShell 7、[uv](https://docs.astral.sh/uv/)、[7-Zip](https://www.7-zip.org/) | 安装脚本创建 Python 3.12 环境并解压播放器。已有兼容 DLL 可通过 -Mpv 指定，无需 7-Zip | 系统工具独立安装。PowerShell 为 MIT，uv 为 MIT / Apache-2.0，7-Zip 见其发行许可 |
| DSH Web 宿主、Node.js 22+ | 宿主提供 webServer 和侧栏。开发联调使用 DSH 0.4.0-rc.1 的 Cordis 和工具服务。没有安装宿主无法使用侧栏 | 使用已有 DSH 发行版及其许可，无需宿主源码。随宿主提供的 Node.js 可用 |
| [FeelUOwn 5.2](https://github.com/feeluown/FeelUOwn/tree/d45bab45acfaaf896b78f6ee64ca1815e08effc1) 与 [QQ 插件 1.0.17](https://github.com/feeluown/feeluown-qqmusic/tree/36dff6e6dd95ea16e3f343fe94ae2c33717c7f3a) | 脚本从指定提交安装。提供登录、曲目、播放和歌单能力。平台接口变化可能影响使用 | FeelUOwn 为 GPL-3.0-or-later。QQ 插件的安装元数据未声明明确授权，使用前请核对上游条款 |
| [libmpv](https://mpv.io/installation/) | 安装器独立下载并核对 [Windows 构建](https://github.com/shinchiro/mpv-winbuild-cmake/releases/tag/20261210) 的 SHA-256。缺失时无法播放 | 以对应构建及编解码组件许可为准，未在此分发二进制 |
| Python 3.12、PyQt6、WebEngine、Pillow 等 | uv 安装 [依赖表](requirements.txt)。Qt 提供本机授权窗口，Pillow 处理可选封面 | [Python](https://docs.python.org/3/license.html) 为 PSF 许可，[PyQt6](https://www.riverbankcomputing.com/software/pyqt/intro) 为 GPLv3 或商业许可，[Pillow](https://pillow.readthedocs.io/en/stable/about.html#license) 为 HPND，其他组件按原许可 |
| QQ 音乐账号 | 使用者自行授权，曲目及最高可用音质由平台、地区和会员权益决定。无须运行 QQ 音乐客户端 | 不附送账号、音源文件或会员权益 |
| 可选的 DSH 任务与模型、生图接口 | 不启用也可以听歌、使用本地推荐和手动皮肤。启用后可能消耗模型或图片额度 | 使用各自服务的条款与账号 |

不依赖指定盘符、开发者的 DSH 源码、Codex、网易云账号或其他人的运行目录。仅支持有桌面会话的本机 Web 页面，拒绝远程和反向代理访问。

## 快速安装

在本机 PowerShell 7 中执行。需要可访问 GitHub 和 Python 包索引。先退出同名插件的旧版本。

~~~powershell
git clone https://github.com/nuoningy-eng/dsh-plugin-music.git
Set-Location dsh-plugin-music
pwsh ./setup.ps1
pwsh ./setup.ps1 -Check
node baseline.mjs
dsh plugin --profile web add "link:$((Get-Location).Path.Replace('\','/'))"
~~~

也可以解压发布包并从解压目录开始。link 方式需要保留目录。使用你平时的方式启动或重新加载 DSH Web，进入「我的音乐 → 账号 → 连接账号」。只有本机独立授权窗口需要扫码，不要把登录状态、二维码或浏览器数据发给 Agent。第一次同步可能需要几分钟。若没有侧栏，确认当前 Web 配置加载了本包的 cordis.patch.yml 和 client 模块，可在宿主的本机地址打开 /music/。

- 安装前可运行 `pwsh ./setup.ps1 -Check`，它不下载依赖，未安装时报告缺失。安装后的自检会加载 Qt、音源和 libmpv。baseline.mjs 用临时空用户启动进程，不登录或播放。
- 单击歌名播放，底栏曲名展开歌词和评论。点红心直接写入，取消会再次确认。使用「＋ 歌单」加入自己创建且已同步完整的歌单，预览后再写入。可选中最多 30 首，重名同艺人自动跳过。遇到结果不确定先同步确认。
- 「外观与私选」可选默认歌单、跟随系统、深浅模式、主题色、紧凑列表和跟随封面配色。默认手动选歌单，按年份命名只是可选习惯。
- 无需生图接口即可使用主题配色。浏览器里的外观偏好仅保存在当前设备与站点。

## 可选的每周私选

账号同步后，在「外观与私选」启用，每周五北京时间 18 点由 DSH Schedule 向新会话发送编排请求。要求宿主提供 tools、schedule、可用的默认模型和工具调用权限。没有这些能力时不会自动替代为其他模型。开启前请确认模型的数据政策，偏好摘要、歌单名称、点赞主题与候选曲目信息会进入默认模型会话。关闭时会暂停插件管理的任务。切换账号后需要重新绑定。已有其他推荐任务时请避免重复开启。

每次生成 5 期，每期 10–20 首，新发现与红心混排。结果按账号、周次、曲目和重复检查后一次性保存。候选不足时不覆盖上一期。任务依赖 DSH 运行环境，模型输出不合格或会话权限不足时请在 DSH 自动化中检查。推荐不会自动播放或更改 QQ 歌单。

每期有首次推荐日期，按北京时间自然日轮换。播放或暂停时优先恢复当前队列。可以手动切换私选，或「赞这期」帮助下一周选题。

## 可选的生成封面

在启动 DSH 前配置下列环境变量，并在「外观与私选」中单独启用。端点应支持 POST JSON，字段为 model、prompt、size、n，返回 data[0].b64_json。仅接受 HTTPS 或本机回环 HTTP。密钥由用户的服务管理器配置，勿写入仓库、日志或截图。

- DSH_MUSIC_IMAGE_URL 为完整的受信任图片生成端点。
- DSH_MUSIC_IMAGE_MODEL 为该服务支持的模型名称。
- DSH_MUSIC_IMAGE_KEY 为可选 Bearer 密钥。

每次新私选发布后，按各期意境选择预设的通用画面描述，最多发起 5 次生成请求。不会将曲目、歌词、用户资料发给生图接口。图片仅存本机。无图片或生成失败时使用按主题计算的配色，不阻塞播放。

## 文件与卸载

默认位于当前用户 LocalAppData 下的 DSHMusic。runtime 存放引擎依赖，data 存放账号配置、歌单、偏好与本机状态，cache 存放曲目资料、私选封面与当前播放的临时缓冲。控制访问权限，请勿上传这些目录。正常播放依赖在线授权，不提供离线下载或解密。缓存不可用时保留内存播放。

可在运行安装器和启动 DSH 前设置绝对路径环境变量 DSH_MUSIC_RUNTIME、DSH_MUSIC_MPV、DSH_MUSIC_DATA、DSH_MUSIC_PROFILE 和 DSH_MUSIC_CACHE。变更后同一进程使用同一配置。先暂停插件的定时任务，再通过 DSH 移除插件。卸载不自动清除本机资料。

## 测试

~~~powershell
pwsh ./setup.ps1 -Tests
$py = Join-Path $env:LOCALAPPDATA 'DSHMusic/runtime/venv/Scripts/python.exe'
& $py -m pytest -q (Get-ChildItem -Name test_*.py)
$env:SILENT_AO = '1'
& $py playback_test.py
& $py check_buffer.py
npm ci --ignore-scripts
npm test
npm run test:ui
~~~

UI 测试需 Chrome。测试使用合成数据、静音 PCM 或模拟接口，不提交真实账号变更。实际 QQ 会员播放、模型会话与外部生图效果依赖使用者自己的服务。

## 许可

本仓库自有代码采用 [MIT + No Capture 1.1](LICENSE)（LicenseRef-MITNC-1.1），属于附带限制的源码可见许可，不是标准 MIT 或 OSI 开源许可。详见[许可项目](https://github.com/the-shop/mitnc/tree/v1.1)。独立安装的第三方项目仍适用各自许可。仓库不包含其源码、补丁、运行环境或用户音乐资料。未授予对任何第三方作品的权利。打包分发第三方依赖前，请单独核对许可兼容性。
