# ScenarioMark · 预测复盘与比较

[**免安装核对两版 CSV**](https://eric2003yuan-sys.github.io/scenariomark/compare.html#zh) · [真实数据案例](https://eric2003yuan-sys.github.io/scenariomark/case.html#zh) · [单条预测复盘](https://eric2003yuan-sys.github.io/scenariomark/#zh) · [English](README.md)

**模型真的变准了，还是评分时换了一批样本？** ScenarioMark 会把两版低、中、高三档概率预测与实际结果对齐。你可以查看哪些行被排除、哪条日期变了、哪家结果对不上，以及两版在同一批事件上的分数。

Python 3.10 及以上 · 运行只用标准库 · [MIT 软件许可](LICENSE) · [下载](https://github.com/eric2003yuan-sys/scenariomark/releases/latest) · [反馈](https://github.com/eric2003yuan-sys/scenariomark/issues/new/choose)

## 一分钟试用

打开[双版本核对页](https://eric2003yuan-sys.github.io/scenariomark/compare.html#zh)。同一个赛季的两份公开存档都覆盖 380 场。切换到“ID 和日期都一致”，只剩 245 场。回到“只认事件 ID”再选择“严格等于 1”，只剩 227 场。点击事件可以看到原始记录，有些四位小数概率相加为 0.9999 或 1.0001。[示例来源与许可](examples/league/README.md)

用自己的数据时，点击“用自己的 CSV”，下载三张模板。A 和 B 两份预测表使用相同、跨版本不变的事件编号。每列概率为 0 到 1 的小数。第三张表放实际值，第四张可选表用于核对另一来源的结果。上下边界必须事先定义，实际值等于边界时归入相应的外侧情景。文件在本机处理，导出的 JSON 包含输入记录，分享前请检查。

## 用命令行重跑

在虚拟环境中安装下面的发行包。示例命令在下载的项目目录中执行。

```sh
python -m pip install https://github.com/eric2003yuan-sys/scenariomark/releases/download/v0.2.0/scenariomark-0.2.0-py3-none-any.whl
scenariomark compare examples/league/A.csv examples/league/B.csv examples/league/outcomes.csv --low -1 --high 1 --allow-rounding --json pairs.json
```

- 默认只按 ID 对齐，日期不同单独标出。增加 `--match-date` 可要求日期也相同。
- 默认严格校验概率。只有主动开启 `--allow-rounding`，才会对四位小数精度内、合计偏差不超过 0.00015 的概率按比例修正。原值和行号保留。
- 两份预测表最后一列可加 `issued_at`，实际结果表可加 `resolved_at`。使用 `--as-of` 时所有文件必须带时区时间戳。工具选取截止时点已知的最新版本，无法还原已覆盖或从未保留的记录。
- 用 `--check-outcomes` 指定另一份结果，冲突时双方都不计分。用 `--require-complete` 要求覆盖全部事件，便于接入自动化测试。[详细口径](docs/compare.md)

[两份真实公开档案的对照](examples/coverage/README.md)中，两家各自全部记录的评分顺序，在统一日期后已发生反转。进一步比较 215 场共同比赛，顺序仍然与最初不同。预测提前量未完全对齐，不能据此判断模型长期优劣。

## 先看一个例子

假设要预测包裹相对约定时间提前或延迟几个小时。提前记负数，延迟记正数。

| 情景 | 事先约定的范围 | 预测概率 |
| --- | --- | ---: |
| A | 提前至少 2 小时 | 60% |
| B | 提前不足 2 小时、准时或延迟不足 6 小时 | 30% |
| C | 延迟至少 6 小时 | 10% |

实际提前 3 小时送到，兑现的是 **A**。若把上下界都定成 6 小时，就会错算成 B。工具按两个外侧目标各自的数值判定，情景的名称和书写顺序不影响结果。

## 打开演示

可以直接打开上方的在线演示。要在自己的电脑上离线运行，请在 Python 3.10 及以上版本的虚拟环境中执行以下命令。

```sh
python -m pip install https://github.com/eric2003yuan-sys/scenariomark/releases/download/v0.2.0/scenariomark-0.2.0-py3-none-any.whl
scenariomark demo --html demo.html --lang zh --save-input demo.jsonl
```

双击 `demo.html`。页面默认显示 `ETA-240`，即上面的例子。把滑块从提前 3 小时拖到延迟 6 小时，或点情景 C。因为实际结果离原来最看好的情景更远，排序概率分数从 **0.085 升至 0.585**。试算只影响这一条的展示，点击“还原实际值”即可恢复。

演示含 240 条已结算预测和 4 条待结算预测，全部由程序模拟。最后 30 条特意降低了预测与结果的关联程度，以展示近期误差变化。

## 怎么读报告

- **布里尔分数（Brier）**衡量各情景概率与实际结果的偏差。这里除以了情景数 3。若与使用各类误差之和的软件对比，需先统一口径。
- **排序概率分数（RPS）**还考虑错了多远。把概率集中在实际结果的另一端，比集中在相邻区间罚得更重。两项分数都是越低越好，可以和三个情景各给 1/3 概率的基准对照。
- **校准误差（ECE）**把相似概率的情景分组，算每组平均预测概率和实际频率相差多少，再按组内情景数加权。图中点落在虚线下方，说明该组预测概率高于实际发生频率。可切换低位、中位、高位分别核对。
- **近期 Brier 变化**等于最近一组平均分减此前全部记录的平均分。正数表示最近误差变大。样本构成的变化也会影响分数，不能单凭这一项判定模型退化。
- **逐条核对**可以按 RPS 从高到低查看误差较大的记录。点击编号可回到该条预测。待结算记录不参与评分。

## 接入自己的数据

第一条命令读取源代码目录中的[小样例](examples/sample.jsonl)，可替换成自己的文件路径。第二条命令使用上一步生成的模拟数据。

```sh
scenariomark audit examples/sample.jsonl --lang zh --html report.html --json result.json
scenariomark audit demo.jsonl --as-of 2026-05-15T12:00:00Z --lang zh --html replay.html
```

每行一个 JSON 对象，参考[输入示例](examples/sample.jsonl)。`id` 要唯一，`issued_at` 是发出预测的时间，`resolved_at` 是结果已知的时间，`actual` 是实际观测值。待结算记录可同时省略后两项。时间必须包含时区。`--as-of` 限定历史复盘时点，之后发出的预测不展示，当时结果未知的记录列为待结算。

每条预测必须恰好有三个情景。`label` 是名称，`probability` 是 0 到 1 之间的概率，三项相加等于 1。`target` 的单位和 `actual` 相同。三个目标必须各不相同，最低与最高目标必须是事先定义的两条边界，中间目标只用来确定排序。如果原始数据只有三个点估计，或三个情景彼此重叠，请先明确事件定义。

```python
from scenariomark import Scenario, score

items = [Scenario("A", 0.6, -2), Scenario("B", 0.3, 0), Scenario("C", 0.1, 6)]
print(score(items, actual=-3).winner)  # A
```

单份 JSONL 复盘不会猜测缺失的目标或自动调平概率。输入问题会指明记录位置。输出路径已存在时，命令会停止以保护旧文件。请将不同口径和预测期限的数据分开评估。HTML 和 JSON 都含逐条记录，分享前请确认可以公开。

[完整公式与局限](docs/method.md) · [百分比目标示例](examples/percent_targets.py) · [参与开发](CONTRIBUTING.md)
