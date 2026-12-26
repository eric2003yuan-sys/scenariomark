# ScenarioMark · 情景预测复盘

[**免安装在线演示**](https://eric2003yuan-sys.github.io/scenariomark/#zh) · [下载发行版](https://github.com/eric2003yuan-sys/scenariomark/releases/latest) · [反馈使用体验](https://github.com/eric2003yuan-sys/scenariomark/issues/new/choose)

[English](README.md) · Python 3.10 及以上 · 运行时仅用标准库 · [MIT 许可证](LICENSE)

预测给了三种结果和各自的概率。等实际结果出来，究竟是哪一种兑现了？当初给出的概率有多准？ScenarioMark 可以逐条核对，也能把一组历史预测做成离线交互报告。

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
python -m pip install https://github.com/eric2003yuan-sys/scenariomark/releases/download/v0.1.0/scenariomark-0.1.0-py3-none-any.whl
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

工具不会猜测缺失的目标或自动调平概率。输入问题会指明记录位置。输出路径已存在时，命令会停止以保护旧文件。请将不同口径和预测期限的数据分开评估。HTML 和 JSON 都含逐条记录，分享前请确认可以公开。

[完整公式与局限](docs/method.md) · [百分比目标示例](examples/percent_targets.py) · [参与开发](CONTRIBUTING.md)
