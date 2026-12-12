# tsoi-dub

用 **维克多·崔（Виктор Цой / Kino）** 的声音做俄语游戏解说。

```
俄语解说稿 → TTS 干声（Edge-TTS）→ RVC 换音色（victorcoy 模型）→ 响度标准化
```

**实测结论：RVC 这条路最像。** 详见文末「选型实测」。

---

## 用法

```powershell
cd E:\vidaos\tsoi-dub
$py = 'E:\vidaos\envs\tsoi\Scripts\python.exe'

# 环境自检
& $py -m tsoi_dub.cli check

# 一条命令出片（当前 config 默认走 RVC）
& $py -m tsoi_dub.cli dub samples\ep01_ru.txt -o out\ep01.wav

# 只看俄语发音对不对（不换声）
& $py -m tsoi_dub.cli tts samples\ep01_ru.txt -o out\dry.wav

# 只换声（拿已有干声）
& $py -m tsoi_dub.cli vc out\dry.wav -o out\voiced.wav
```

文稿写法：

```
普通句子。下一句！
                    ← 空行 = 段落停顿
[pause:1.5]         ← 手动插 1.5 秒停顿
```

长句（>140 字符）会自动在逗号/分号处拆开，避免一口气读不完；俄语重音由 TTS 自动标注。

---

## 图形界面（XP 风格）

双击 **`启动界面.bat`**，或者：

```powershell
& $py -m tsoi_dub.gui
```

自绘的无边框窗口 + Luna 蓝色标题栏（可拖动）、宋体、立体按钮，走 Windows XP 那套观感。
界面只负责选稿/选声音/看进度，真正的活交给 `cli` 子进程跑，所以**不会因为加载模型而卡住**。

界面上能调的：

| 控件 | 对应参数 |
|---|---|
| 换声引擎 | `vc.engine` |
| 音色强度 | `vc.rvc_index_rate` |
| 辅音保护 | `vc.rvc_protect` |
| 移调（半音） | `vc.rvc_f0_up_key` |
| TTS 音色 | `tts.voice` |

自检（不开窗口，直接渲染一张图）：

```powershell
& $py -m tsoi_dub.gui --shot out\gui.png
```


---

## 两个环境

| 用途 | 路径 |
|---|---|
| 主环境（TTS + 编排 + Seed-VC） | `E:\vidaos\envs\tsoi` |
| RVC 环境（fairseq 老栈） | `E:\vidaos\envs\rvc` |

**为什么要两个**：RVC 需要 `fairseq 0.12.2` + `numpy 1.23`，和 Seed-VC 的 `numpy 1.26 / transformers 4.46` 互相打架。
所以 RVC 单独一个 venv，用 `.pth` 文件共享主环境的 torch（省 2.5GB 重复安装）：

```
envs\rvc\Lib\site-packages\_shared_tsoi.pth  →  E:\vidaos\envs\tsoi\Lib\site-packages
```

`cli` 通过子进程调 `scripts/rvc_convert.py`，两个环境互不污染。

### RVC 环境是怎么建成的（踩坑记录）

在这台 Windows 机器上装 RVC 不顺利，四处要打补丁。**如果以后要重建，照这个来**：

1. **fairseq 编不过** — PyPI 的 `fairseq-0.12.2.tar.gz` 缺 `clib/libbase`、`clib/libnat`、`examples/operators` 三个扩展的源码。
   改 `setup.py` 把这三处 `extensions.extend(...)` 注释掉（运行时用不到：`libbase` 全仓库无引用，`libnat` 只有 `insertion_transformer` 用）。
   另需先建好空的 `fairseq/examples/` 目录，否则 setup.py 会尝试在 Windows 上建符号链接而失败。
2. **torch 2.6 的 `weights_only`** — fairseq 的 `torch.load` 会被安全策略拒绝。
   `scripts/rvc_convert.py` 在导入 rvc_python 前把 `torch.load` 的默认值改回 `False`。
3. **依赖解析死锁** — `fairseq` 要 `omegaconf<2.1`，`hydra-core` 又要 `>=2.0.5`，pip 直接 `ResolutionImpossible`。
   用 `--no-deps` 装 fairseq，再手动补 `bitarray` / `sacrebleu` / `hydra-core`。
4. **`rmvpe.onnx` 下载失败会崩** — `rvc_python/download_model.py` 里 `requests.get` 没做异常处理。
   已改成 try/except 跳过（本来也没装 onnxruntime）。

底模（`hubert_base.pt`、`rmvpe.pt`）必须手动放到
`envs\rvc\Lib\site-packages\rvc_python\base_model\`，包会去 HuggingFace 下（这边连不上）。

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
音色来源正确；而 Seed-VC 的高分是用「说话参考音」算出来的，本质是"像那一段录音"。
人耳盲听时 RVC 版被认为最像。**数字只用于横向比较同一批实验，最终以耳朵为准。**

也试过但没采用的路线：
- **歌曲人声做参考**：Seed-VC 会把参考音的基频带进输出，崔唱副歌约 220Hz，解说直接被推到 200Hz+，男声失效
- **歌曲低音区 + 参考音降调**：音高修回来了，但降调改变共振峰，音色损失明显（0.489）

---

## 目录

```
tsoi-dub/
├── config.yaml
├── samples/                 demo_ru.txt, ep01_ru.txt
├── refs/
│   ├── fans/fans_1..3.wav   1986 问答（Seed-VC 参考音）
│   ├── song/song_1..3.wav   歌曲人声
│   └── songlow/             歌曲低音区
├── models/silero/           Silero 俄语模型（备用 TTS）
├── tsoi_dub/
│   ├── cli.py               命令行
│   ├── text_utils.py        分句 / 停顿标记
│   ├── tts_edge.py          Edge-TTS
│   ├── tts_silero.py        Silero（离线备用）
│   ├── convert.py           Seed-VC 封装
│   ├── convert_rvc.py       RVC 封装（子进程）
│   └── audio.py             ffmpeg 封装
└── scripts/
    ├── warmup.py            Seed-VC 权重预下载
    ├── rvc_convert.py       RVC 推理（在 rvc 环境跑）
    ├── speaker_sim.py       说话人相似度打分
    ├── find_ref.py          从长音频筛片段
    ├── pick_song_ref.py     从人声干轨筛片段
    ├── pitch_ref.py         参考音移调
    └── sweep.py             参数扫描
```

---

## 注意

- **换声要整段跑**：RVC 逐句跑会有接缝，一次喂整条音轨才连贯。
- 崔于 1990 年去世。声音在我国《民法典》第 1019 条参照肖像权保护，
  俄罗斯民法典 152.1/152.2 亦有规定。**个人怀念、内部试听问题不大，
  公开发布或商用风险很高**，尤其涉及政治、广告内容。

---

## 从源码运行

本仓库**只包含代码**。模型权重、音频素材、打包好的安装包都不在仓库里。

```powershell
# 1) Python 3.10 环境
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2) 配置
copy config.example.yaml config.yaml
#    然后改里面的 ffmpeg / 模型 / rvc_python 路径

# 3) 自检（会告诉你缺什么）
.\.venv\Scripts\python.exe -m tsoi_dub.cli check

# 4) 出片
.\.venv\Scripts\python.exe -m tsoi_dub.cli dub samples\ep01_ru.txt -o out\ep01.wav

# 5) 图形界面
.\.venv\Scripts\python.exe -m tsoi_dub.gui
```

RVC 需要单独的环境（fairseq 依赖很老），建法见上文「RVC 环境是怎么建成的」一节。

### 你需要自备

| 东西 | 说明 |
|---|---|
| `victorcoy.pth` + `.index` | 第三方发布的崔的声音模型，本仓库不转载 |
| 参考音（用 Seed-VC 时） | 自行取得合法来源的 10~25 秒人声 |
| `hubert_base.pt` / `rmvpe.pt` | rvc-python 首次运行会自动下载 |

## 免责声明

本项目用于**技术研究与个人纪念**。用它生成的内容若公开发布，请自行确认：

- 是否取得声音权利人（或其继承人）的许可
- 是否符合发布平台关于「AI 合成声音 / 深度伪造」的规定
- 是否会让公众误以为是本人的真实发言

**不要把生成的音频用于冒充、诈骗、政治宣传或商业广告。**

