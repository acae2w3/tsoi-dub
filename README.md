# tsoi-dub

用 **维克多·崔（Виктор Цой / Kino）** 的声音做俄语游戏解说。

```
俄语解说稿 → TTS 干声（Edge-TTS）→ RVC 换音色（victorcoy 模型）→ 响度标准化
```

![界面](docs/gui.png)

**实测结论：RVC 这条路最像。** 详见「选型实测」。

> 仓库只含代码。模型权重、音频素材、安装包都不在仓库里 —— 见 [从源码运行](#从源码运行)。

---

## 安装版

不想折腾环境的话，直接用 Release 里的安装包（含全部 Python 环境、模型、ffmpeg，约 8 GB）：

**[下载 TsoiDub-Setup](https://github.com/acae2w3/tsoi-dub/releases)**

四个文件（`.exe` + 三个 `.bin`）**必须放在同一目录**再运行 `.exe`。装在
`%LOCALAPPDATA%\Programs\TsoiDub`，不需要管理员权限。

---

## 用法

```powershell
cd tsoi-dub
$py = '.\.venv\Scripts\python.exe'

& $py -m tsoi_dub.cli check                        # 环境自检
& $py -m tsoi_dub.cli dub samples\ep01_ru.txt -o out\ep01.wav   # 一条命令出片
& $py -m tsoi_dub.cli tts samples\ep01_ru.txt -o out\dry.wav    # 只要俄语干声
& $py -m tsoi_dub.cli vc  out\dry.wav -o out\voiced.wav         # 只换声
& $py -m tsoi_dub.gui                              # 图形界面
```

文稿写法：

```
普通句子。下一句！
                    ← 空行 = 段落停顿
[pause:1.5]         ← 手动插 1.5 秒停顿
```

长句（>140 字符）会自动在逗号/分号处拆开，避免一口气读不完；俄语重音由 TTS 自动标注。

可选参数（覆盖 `config.yaml`）：

```powershell
& $py -m tsoi_dub.cli dub 稿.txt -o 出.wav --engine rvc --index-rate 0.8 --protect 0.4 --pitch -2 --voice dmitry
```

---

## 图形界面（XP 风格）

双击 `启动界面.bat`，或 `python -m tsoi_dub.gui`。

自绘的无边框窗口 + Luna 蓝色渐变标题栏（可拖动）、宋体、立体渐变按钮、绿色进度条，
走 Windows XP 那套观感。界面只负责选稿/选声音/看进度，真正的活交给 `cli` 子进程跑，
所以**加载模型时界面不会假死**，中途可以停止。

| 控件 | 对应参数 |
|---|---|
| 换声引擎 | `vc.engine` |
| 音色强度 | `vc.rvc_index_rate` |
| 辅音保护 | `vc.rvc_protect` |
| 移调（半音） | `vc.rvc_f0_up_key` |
| TTS 音色 | `tts.voice` |

不开窗口直接渲染截图（自检用）：

```powershell
& $py -m tsoi_dub.gui --shot out\gui.png
```

---

## 两个环境

RVC 依赖 `fairseq 0.12.2` + `numpy 1.23`，和 Seed-VC 的 `numpy 1.26 / transformers 4.46`
互相打架，所以拆成两个 venv，`cli` 通过子进程调用，互不污染：

| 用途 | 环境 |
|---|---|
| 主环境（TTS + 编排 + Seed-VC） | `.venv` |
| RVC 环境（fairseq 老栈） | 另一个 venv，路径写进 `vc.rvc_python` |

RVC 那个 venv 用 `.pth` 共享主环境的 torch，省一份 2.5 GB：

```
<rvc-venv>\Lib\site-packages\_shared_tsoi.pth  →  <main-venv>\Lib\site-packages
```

### RVC 环境是怎么建成的（踩坑记录）

在 Windows 上装 RVC 不顺利，四处要打补丁。**如果以后要重建，照这个来**：

1. **fairseq 编不过** — PyPI 的 `fairseq-0.12.2.tar.gz` 缺 `clib/libbase`、`clib/libnat`、
   `examples/operators` 三个扩展的源码。改 `setup.py` 把这三处 `extensions.extend(...)` 注释掉
   （运行时用不到：`libbase` 全仓库无引用，`libnat` 只有 `insertion_transformer` 用）。
   另需先建好空的 `fairseq/examples/` 目录，否则 setup.py 会尝试建符号链接而失败。
2. **torch 2.6 的 `weights_only`** — fairseq 的 `torch.load` 会被安全策略拒绝。
   `scripts/rvc_convert.py` 在导入 `rvc_python` 前把 `torch.load` 默认值改回 `False`。
3. **依赖解析死锁** — `fairseq` 要 `omegaconf<2.1`，`hydra-core` 又要 `>=2.0.5`，
   pip 直接 `ResolutionImpossible`。用 `--no-deps` 装 fairseq，再手动补
   `bitarray` / `sacrebleu` / `hydra-core`。
4. **`rmvpe.onnx` 下载失败会崩** — `rvc_python/download_model.py` 里 `requests.get`
   没做异常处理，改成 try/except 跳过（本来也没装 onnxruntime）。

底模（`hubert_base.pt`、`rmvpe.pt`）要手动放到
`<rvc-venv>\Lib\site-packages\rvc_python\base_model\`。

---

## 参数

| 参数 | 作用 | 建议 |
|---|---|---|
| `tts.voice` | Edge 音色 | `dmitry`（男）/ `svetlana`（女） |
| `tts.pitch` | 音高 | `"-20Hz"` 更低沉 |
| `vc.rvc_index_rate` | 越像崔 | 0.6~0.8；太高会糊 |
| `vc.rvc_protect` | 保护清辅音 | 0.33~0.5 |
| `vc.rvc_f0_up_key` | 移调（半音） | 0 = 保持原音高；嫌高就 `-2`~`-4` |
| `vc.rvc_half` | 半精度 | **false**（true 会出噪声） |
| `mix.target_lufs` | 成片响度 | -16（B站/YouTube 常用） |

---

## 选型实测

同一段俄语干声、同一套参数，换音源/引擎的客观对比
（「对崔音色中心」= 把崔的说话声与演唱声嵌入平均后的余弦相似度）：

| 方案 | 输出基频 | 对崔音色中心 |
|---|---|---|
| 换声前的干声（基准） | 114 Hz | 0.219 |
| Seed-VC + 1986 问答说话声 | 123 Hz | **0.663** |
| **RVC victorcoy 模型（采用）** | 123 Hz | 0.495 |
| Seed-VC + 《Группа крови》人声 | 221 Hz ⚠️ | 0.634 |
| Seed-VC + 歌曲低音区（参考音降调） | 128 Hz | 0.489 |

**为什么最终用 RVC，尽管它的数字不是最高**：它的模型是从崔本人的真实录音训练的，
音色来源正确；而 Seed-VC 的高分是用「说话参考音」算出来的，本质是「像那一段录音」。
人耳盲听时 RVC 版被认为最像。**数字只用于横向比较同一批实验，最终以耳朵为准。**

也试过但没采用的路线：

- **歌曲人声做参考**：Seed-VC 会把参考音的基频带进输出，崔唱副歌约 220 Hz，
  解说直接被推到 200 Hz+，男声失效
- **歌曲低音区 + 参考音降调**：音高修回来了，但降调改变共振峰，音色损失明显（0.489）

---

## 目录

```
tsoi-dub/
├── config.example.yaml      配置模板（复制成 config.yaml 再改）
├── requirements.txt
├── 启动界面.bat             双击开 GUI
├── docs/gui.png
├── samples/                 俄语示例文稿
├── tsoi_dub/
│   ├── cli.py               命令行
│   ├── gui.py               XP 风格界面
│   ├── text_utils.py        分句 / 停顿标记
│   ├── tts_edge.py          Edge-TTS
│   ├── tts_silero.py        Silero（离线备用）
│   ├── convert.py           Seed-VC 封装
│   ├── convert_rvc.py       RVC 封装（子进程）
│   └── audio.py             ffmpeg 封装
├── scripts/
│   ├── warmup.py            Seed-VC 权重预下载
│   ├── rvc_convert.py       RVC 推理（在 rvc 环境跑）
│   ├── speaker_sim.py       说话人相似度打分
│   ├── find_ref.py          从长音频筛片段
│   ├── pick_song_ref.py     从人声干轨筛片段
│   ├── pitch_ref.py         参考音移调
│   └── sweep.py             参数扫描
└── installer/               Inno Setup 打包脚本
```

---

## 从源码运行

```powershell
# 1) Python 3.10 环境（3.13 跑不了：seed-vc 要求 numpy<2）
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2) 配置
copy config.example.yaml config.yaml
#    然后改里面的 ffmpeg / 模型 / rvc_python 路径

# 3) 自检（会告诉你缺什么）
.\.venv\Scripts\python.exe -m tsoi_dub.cli check

# 4) 出片
.\.venv\Scripts\python.exe -m tsoi_dub.cli dub samples\ep01_ru.txt -o out\ep01.wav
```

RVC 需要单独的环境（fairseq 依赖很老），建法见上文「RVC 环境是怎么建成的」。

### 你需要自备

| 东西 | 说明 |
|---|---|
| `victorcoy.pth` + `.index` | 第三方发布的崔的声音模型，本仓库不转载 |
| 参考音（用 Seed-VC 时） | 自行取得合法来源的 10~25 秒人声 |
| `hubert_base.pt` / `rmvpe.pt` | rvc-python 首次运行会自动下载 |

---

## 注意

- **换声要整段跑**：RVC 逐句跑会有接缝，一次喂整条音轨才连贯。
- **TTS 需要联网**：俄语配音走 Edge-TTS（微软在线服务）；RVC 换声全在本地。

## 免责声明

本项目用于**技术研究与个人纪念**。崔于 1990 年去世，声音在我国《民法典》第 1019 条
参照肖像权保护，俄罗斯民法典 152.1/152.2 亦有规定。

用它生成的内容若公开发布，请自行确认：

- 是否取得声音权利人（或其继承人）的许可
- 是否符合发布平台关于「AI 合成声音 / 深度伪造」的规定
- 是否会让公众误以为是本人的真实发言

**不要把生成的音频用于冒充、诈骗、政治宣传或商业广告。**
