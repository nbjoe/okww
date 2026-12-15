# OK-WW 在 MuMu「开发」实例上的 Winlator 验证

本仓库记录 [OK-WW 上游项目](https://github.com/ok-oldking/ok-wuthering-waves) 在 MuMu 与 Winlator 中的兼容性实验，包含独立适配工具、[开发日志](logs/开发日志.md)、[验证报告](logs/验证报告.md) 和 [长测趋势图](logs/长测趋势.png)。工具按本机开发实例配置，使用前请核对 ADB 地址、容器名称和文件路径。

> 文档中的 `logs/evidence/` 和 `cache/` 指本地实验目录。原始截图、运行记录、测试数据及第三方二进制包未随仓库发布。重建报告和回放历史测试需要相应的本地数据。下方启动步骤适用于已完成部署的实例。

**从 Winlator 左上角菜单打开 Shortcuts，点 OK-WW (MuMu) 卡片下的 ▶。** 实测约 10 秒进入 OK-WW v3.8.28 China 简体中文主界面。当前没有远程画面，顶部的目标显示已断开属于预期状态。关闭主窗口可返回快捷方式页。无需每次打开 ADB，也无需再次解压。

|要查看的内容|位置|
|---|---|
|启动图示|[Winlator 快捷方式](logs/evidence/19-shortcut-list.png) · [长测后重新启动的中文界面](logs/evidence/27-final-zh.png)|
|中断续接、操作记录和已知问题|[开发日志](logs/开发日志.md)|
|原始测量、口径、延迟和输入统计|[验证报告](logs/验证报告.md) · [原始数据](logs/evidence/)|
|12 月 13 日暂停与续测|[中断轮核对](logs/evidence/audit-1080roi.json) · [完整复测](logs/evidence/audit-1080retryroi.json) · [长测趋势](logs/长测趋势.png) · [分段快照](logs/evidence/checkpoints/)|
|分散点击与最终检查|[十分钟分散点击](logs/evidence/audit-1080spreadroi.json) · [原包核对](logs/evidence/26-evening-integrity.json) · [运行环境](logs/evidence/28-final-runtime.txt)|
|维护和测试脚本|[tools](tools/)|
|第二阶段 VNC 和 Sunshine + Moonlight|[部署和复测](tools/阶段二复测.md)|
|第三阶段远程 OCR 和局部取图|[复测与证据核对](tools/阶段三复测.md)|
|第四阶段真实键鼠与游戏画面|[复测与断点](tools/第四阶段复测.md) · [阶段结果](logs/第四阶段验证.md)|
|发布包变化|[两个完整包的 SHA-256 对比](logs/evidence/release-check-v3.8.30.json)|

## 当前能做什么

- Winlator 能在这一台 x86-64 MuMu 上运行包内 Windows Python、Qt 主界面、OpenCV 和 OpenVINO CPU OCR。无 Root，未改 APK。Wine 和 OK-WW 原始程序文件保留，使用私有启动入口。
- 在同一 Wine 桌面用**自建 Qt 窗口**实测了窗口句柄、普通 BitBlt、BitBlt_RenderFull、前台截图、按键和点击反馈。默认捕获有失效样本。源窗口被其他窗口局部遮挡时可取图，最小化时无法得到可校验画面。Pynput 鼠标定位不可靠。
- 在 1080p 窗口只读取中间的 1920×320 像素、并发 2 Hz OCR 时，两个独立十分钟试验分别取得 50.36 和 45.63 个有效新帧/秒。后者把 100 次点击分散到整段测试中，均收到反馈。未达到持续 60 FPS。局部取图仅在自建测试脚本中使用，默认 OK-WW 不会自动获得这一优化。
- 第四阶段已用 Sunshine 与 Moonlight 在自建 Windows 窗口验证实际键鼠回传。OK-WW 原生设备管理器在独立配置中能读取《鸣潮》标题画面。**游戏前台悬停未通过**，同一串流切换至自建窗口后两点命中。未向游戏发送点击或键盘操作，未连接账号或运行任务。模拟器和 Windows 主机共用物理机器，不能据此推断实体手机的功耗、温度、USB 性能或账号风险。
- [Winlator](https://github.com/brunodev85/winlator) 随附的 ARM64 Box64 在这个模拟器中单独运行也崩溃。此处采用该版本自带的 x86-64 Wine 副本和同架构 Debian 库。**这套入口专用于此模拟器，不能直接移到 ARM64 手机。**

### 上游接口和实测范围

|接口|源码或文档|验证方法与边界|
|---|---|---|
|启动路径|[v3.8.28 main.py](https://github.com/ok-oldking/ok-wuthering-waves/blob/v3.8.28/main.py) · [配置](https://github.com/ok-oldking/ok-wuthering-waves/blob/v3.8.28/config.py)|兼容入口仍执行上游 main.py。原配置的目标和任务保持不变。测试代码仅定位自己生成的窗口。|
|模型与 Qt|[v3.8.28 锁定依赖](https://github.com/ok-oldking/ok-wuthering-waves/blob/v3.8.28/requirements.txt) · [v3.8.30 锁定依赖](https://github.com/ok-oldking/ok-wuthering-waves/blob/v3.8.30/requirements.txt)|以 ZIP 内的 Windows 模块和实际加载结果为准。检测模型是 ONNX 文件，实际推理由 OpenVINO CPU 运行。没有独立验证 ONNX Runtime、GPU 或 NPU。|
|WGC|[微软对设备支持检查的说明](https://learn.microsoft.com/en-us/windows/uwp/audio-video-camera/screen-capture)|两版启动均记录 WGC 和 HDR 不可用。Windows 版本号不能单独证明实现了对应 API。|
|窗口截图|[PrintWindow](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-printwindow) · [BitBlt](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-bitblt)|包内 working/ok/device/capture_methods/bitblt_utils.py 的 capture_by_bitblt 先取得窗口 DC，可选调用 PrintWindow，再执行 BitBlt 和 GetBitmapBits。实测以像素帧码判断，单独 PrintWindow 返回成功也可能无有效图像。|
|输入|[PostMessageW](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-postmessagew)|发送返回值不足以确认目标完成处理。测试分别记录接收端的按下、释放、坐标，再从截图观察变色或数字变化。|

第三阶段已用自建测试图验证 VNC 的数字识别与点击反馈，以及 Moonlight 视频画面的只读 OCR。VNC 配对测试中，全帧取图每秒完成 6.76 次确认，局部取图为 8.33 次。Moonlight 上的 1080p 短测中，每秒切换 5 张数字卡，350 次识别有 348 次与画面序号精确匹配。以上数据不能代表持续 60 FPS 的视觉处理能力。详细条件与失败记录见[开发日志](logs/开发日志.md)。

## 断点恢复与结果核对

先检查是否仍在运行。窗口被关掉时，测试的进程可能已退出，已经刷到磁盘的分段仍可用。不要用相同的测试名称重新开始，以免覆盖已有记录。当前上午组名称为 `1080roi`，晚间组名称为 `1080retryroi`。

~~~powershell
python -X utf8 tools/runtime.py complete
python -X utf8 tools/device.py run 'cd home/xuser-1/.wine/drive_c/OKWW-Test; ls -lh *1080*roi*'
~~~

测试尚在进行时，`--checkpoint` 仅复制已有的分段到独立的时间戳目录。测试退出后用 `--collect` 将可用的原始记录和 SHA-256 校验结果归档。它会拒绝覆盖内容不同的同名文件。只保留分段的测试会被标为未完成，不能用最后一段代替全程。省略这两个参数可离线重算。

~~~powershell
python -X utf8 tools/soak_check.py 1080retryroi --checkpoint
python -X utf8 tools/soak_check.py 1080retryroi --collect
python -X utf8 tools/soak_check.py 1080roi
python -X utf8 tools/soak_check.py 1080retryroi
python -X utf8 tools/soak_check.py 1080spreadroi
python -X utf8 tools/test_soak_check.py
python -X utf8 tools/trends.py
python -X utf8 tools/report.py
~~~

截图测试以每约 30 秒为一个分段。OCR 的分段是累计准确数和最近 60 次的推理耗时，程序启动后的 100 次连续推理单独计算。完整复测须查看两项最终 JSON、窗口退出记录、并发覆盖时段及原始事件计数。图表依赖本机 Matplotlib，仅查看报告或重算文字不需要安装它。

### 复现一次全程分散点击试验

在普通 Wine 桌面启动两条命令。先确保没有运行中的自动化、诊断或 OK-WW 主程序。应用目录外的测试脚本已部署。示例使用当前时间生成新组名，避免覆盖老数据。OCR 第一轮会先加载模型，再做 100 次连续推理。第二条测试要在第一条开始正式计时后启动。当前实例通常需要约 8–12 秒，可查看下方命令的输出确认。

~~~powershell
$key = '1080' + (Get-Date -Format 'yyyyMMddHHmmss') + 'spreadroi'
python -X utf8 tools/guest.py test tools/ocr_soak.py 635 "ocr-$key"
python -X utf8 tools/device.py run "tail -1 home/xuser-1/.wine/drive_c/OKWW-Test/ocr-$key-intervals.jsonl"
~~~

出现第一条 OCR 分段后，及时启动自建测试窗口。测试计划约第 3 秒第一次点击，此后每 6 秒一次，最后一次约在第 597 秒。运行时不要手动向该窗口输入。测试退出前可用 `--checkpoint` 读取分段。

~~~powershell
python -X utf8 tools/guest.py test tools/stability.py "stability$key" 600
python -X utf8 tools/soak_check.py $key --checkpoint
~~~

两进程结束后执行 `python -X utf8 tools/soak_check.py $key --collect`。如果前一项结束后才开另一项，`overlap_verified` 不会通过。脚本只报告记录本身能证明的时段，不能把分次运行补成一次连续运行。本次实际分散测试组名为 `1080spreadroi`。报告生成器只引用本项目已登记的测试组。

## 安装位置与版本

|层级|本次配置|
|---|---|
|Windows 主机|现有 MuMu 实例 1「开发」，ADB 固定为 127.0.0.1:16416，工具使用 D:\Arknights\MuMuPlayer\nx_main\adb.exe。未给 Windows 系统安装 Debian 库|
|Android|Android 15，API 35，主 ABI x86_64，已安装 com.winlator 11.3，允许通过 run-as 使用应用自身 UID|
|容器|OKWW-Test-01，xuser-1，1920×1080，Wine 10.10，WineD3D，Qt 软件渲染。在 1280×720 桌面上主窗口下部会被裁切|
|正式测试包|[v3.8.28 China full](https://github.com/ok-oldking/ok-wuthering-waves/releases/tag/v3.8.28) 解压在 C:\ok-ww，原 ZIP 保留在模拟器共享 Download|
|Windows 端包内组件|Python 3.12.10 x64，NumPy 2.5.2，ok-opencv-minimal 5.1.0.95，ok-pyside-minimal 6.12.0.post2，pywin32 311，pynput 1.8.2，OpenVINO Minimal 2026.5.1，ONNXOCR PP-OCRv6 0.0.1|
|额外库|Debian 13 amd64 的 glibc、X11、字体、GnuTLS 等库及 busybox-static、patchelf。Qt 使用本机 Anaconda ICU 78.3 的两个 DLL 和按 Qt 实际导入生成的 20 个转发导出。无需给包内 Python 另装依赖|
|外部入口|C:\OKWW-Test\OKWW.cmd → 该版本自带 pythonw.exe → C:\OKWW-Test\compat.py → 原 working\main.py。启动时仅在缺少 WTSIsChildSessionsEnabled 时去除内存中的可选 child_session 设置。脚本还设置 Qt 软件后端、包路径和禁止写入 .pyc 等环境变量|
|调试入口|C:\OKWW-Test\OKWW-Stock.cmd 不做子会话兼容处理。OKWW-Test.cmd 使用控制台 Python 写 startup.log。二者均跳过不兼容的原 Windows 提权批处理|
|私有适配路径|R = /data/data/com.winlator/files/rootfs，L = /data/data/com.winlator/files/okww。原版 Wine 在 R/opt/wine。修改解释器的三个 ELF 副本在 L/wine。库保存在 L/lib，未写入 Android 系统目录|

## 本机维护

以下命令在 Windows PowerShell 的 E:\Github\okww 内运行。检查脚本使用 Python 3.11 或更新版本，仅读取指定开发实例。除完整性检查外无需读取共享 ZIP。

~~~powershell
python -X utf8 tools/runtime.py complete
python -X utf8 tools/integrity.py
python -X utf8 tools/report.py
~~~

- complete 核对原 Wine 文件、适配副本、备份、两个版本偏好、启动器、快捷方式、字体和 ICU。integrity.py 将当前安装和本机 ZIP 的 6319 个文件逐一比对。用户配置、运行日志和临时缓存是额外文件。report.py 使用本地原始记录重新生成验证报告，无需连接模拟器。
- 如果 Shortcuts 没出现，先在 Containers 启动 OKWW-Test-01。看到 Wine 桌面后运行下列第一条，或直接双击 C:\OKWW-Test\OKWW.cmd。若要重建快捷方式，在关闭 OK-WW 但保留 Wine 桌面时运行第二条。确认生成 .lnk 和 .desktop，随后经 Android 返回键 → Exit 退出容器，再运行第三条。重新打开 Winlator 的 Shortcuts。
  
~~~powershell
python -X utf8 tools/guest.py start
python -X utf8 tools/guest.py test tools/desktop.py shortcut
python -X utf8 tools/shortcut.py install
~~~

- 入口日志分别在 L/launch.log、L/guest.log 及 C:\OKWW-Test\compat.log。Wine 在这里不支持 WTS 子会话，WGC/HDR 被上游跳过，Vulkan、OpenGL、声音及预约任务 COM 未通过。内置更新检查遇到 DNS 11002。全局 Settings 页曾因 MIDI 服务缺失崩溃。如需改分辨率，使用容器自身的编辑功能。
- 原 Windows 批处理依赖 fltmc 和 PowerShell。此处验证的是完整包内的 Windows Python 和主程序。未验证安装版 EXE、原启动器提权流程或 Windows 全功能兼容性。

## 在同一个实例里验证新版本

1. 从 [OK-WW 官方发布页](https://github.com/ok-oldking/ok-wuthering-waves/releases) 获取 China full ZIP，保持官方文件名，存放在 cache/releases。不要覆盖共享 Download 中的基线包。
2. 下面以 [v3.8.30](https://github.com/ok-oldking/ok-wuthering-waves/releases/tag/v3.8.30) 为例。先检查新旧发布资产的官方 SHA-256、文件名、布局和变化。检查通过后，--stage 才会把版本放入独立的 C:\OKWW-Checks\v3.8.30\ok-ww。已存在时检查原件，拒绝覆盖差异。测试启动器和日志单独放在同版本目录的 Test 中。
3. 从 Containers 启动 OKWW-Test-01，保持普通 Wine 桌面。每项测试结束后再开始下一项，避免多进程抢焦点。测试完成前不要关闭容器。

~~~powershell
python -X utf8 tools/release_check.py v3.8.30
python -X utf8 tools/release_check.py v3.8.30 --stage
python -X utf8 tools/trial.py v3.8.30 prepare
python -X utf8 tools/trial.py v3.8.30 start
~~~

查看界面后可用 windows 记录主窗，用 close 给该测试版窗口发送关闭请求。ocr、states、bench、loop 分别进行 OCR、窗口状态、720p 键鼠截图短测和 100 次随机数字闭环测试。collect 在全部完成后取回原始记录。最后再运行一次 --stage 复核未改动任何原件。所有操作均保留默认入口，不会将候选版设为当前版。[本次 v3.8.30 界面](logs/evidence/21-trial-3830.png) 和 [测试记录](logs/evidence/v3.8.30/) 已单独保存。

## 在相同版本的新建空容器复建

以下为已执行步骤整理，供灾后复建，**不要在现在的实例上重新初始化**。新 APK、不同容器 ID 或不同原始文件摘要需先重新评估。没有清空现有实例重装演练。

1. 使用相同可调试版本的 Winlator 和 MuMu，创建第一个容器 OKWW-Test-01。使用 1920×1080、Windows 10、WineD3D，首次初始化完成后退出 Wine。确保 run-as com.winlator id 能返回普通应用 UID。
2. 对照 [Debian 官方签名指纹](https://ftp-master.debian.org/keys.html) 和 [三份签名的最终验证记录](logs/evidence/23-signatures.txt)。初次只有一把公钥，晚间已补全并验证。软件包 SHA-256 来自校验后的 Packages.xz。保留 cache/debian 中的固定版索引和包以便离线重建。镜像滚动后若摘要变化需重新验签。清单见 [基础库](logs/evidence/amd64.json)、[加密库](logs/evidence/crypto.json) 和 [辅助工具](logs/evidence/helpers.json)。tools/debs.py --check 复查已保存的指纹、索引和 39 个缓存包的摘要。重新验签用下面的 GPG 命令。
3. 现有缓存可直接运行 runtime.py cache。仅需重建缓存时用 E:\Coding\Python\Anaconda\python.exe 执行 tools/debs.py --bundle，该环境有 lzma 模块。runtime.py provision 要求未创建 L、未安装 OK-WW、原始 Box64 与 ICC 摘要匹配、容器已停止。它备份 Wine 前缀、设置 ELF 副本，并将本容器 sRGB ICC 文件移至 L/srgb.icm，避免 Qt 调用 Wine 未实现的 WcsCreateIccProfile。
4. 运行 entry.py install，随后运行 stage.py 放入同一 v3.8.28 源包。icu.py 会读取现有 Anaconda 与 MinGW，构建私有 DLL。guest.py prepare 部署外部入口和缺失的初始语言配置。以上均在 tools 下，以 python -X utf8 执行。
5. 启动容器，按前述维护段创建和修正快捷方式。运行 complete 与 integrity.py 核对。重建后如果上游要求选择更新源，原测试选择 GitHub，未执行内置更新。

~~~powershell
& 'E:\Coding\Git\usr\bin\gpg.exe' --homedir ./cache/gpg-verify --no-options --no-autostart --batch --no-auto-key-retrieve --status-fd 1 --verify ./cache/debian/InRelease
& 'E:\Coding\Python\Anaconda\python.exe' -X utf8 tools/debs.py --check
~~~

## 回退范围

关闭 OK-WW 和所有测试，经 Winlator 返回键 → Exit 退出 Wine。tools/shortcut.py undo 恢复 Winlator 最早生成的 .desktop，原始参数存在解析问题。tools/entry.py undo 仅恢复 usr/local/bin/box64 和两个版本字段。它会重启 Winlator，并让本模拟器重新遇到原有 ARM 转译问题。重新启用用对应的 install。

以上命令不删除容器、不清除 OK-WW、配置、ICU 链接或私有库，也不自动还原 ICC。原 Box64、启动前偏好、前缀、ICC 和快捷方式分别保存在 L/box64.stock、L/prefs.stock.xml、L/initial-wine、L/srgb.icm 和 L/desktop.stock。均位于应用私有存储，清除 Winlator 数据会一起丢失。
