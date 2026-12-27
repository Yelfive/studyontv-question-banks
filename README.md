# StudyOnTV 题库转换

将 [cn-math-taxonomy](https://github.com/xiaoyang111222/cn-math-taxonomy) 的题库数据转换为 [StudyOnTV 题库 v2 JSON](https://github.com/chadyi/StudyOnTV/blob/main/docs/question-format.md)。
仅供个人家庭学习，保留原作者及 CC BY-NC 4.0 授权。原项目声明题目与答案由 AI 生成，并非教师逐题审定；格式/答案映射通过校验不代表教育内容全部正确。

## 本次结果（固定源版本）

- 源数据共 17,856 道题；成功转换 17,647 道（202 个导入文件），含 1,129 道内嵌 PNG 配图题。
- 三年级共 1,105 道：929 道选择题、104 道填空题、72 道配图题。原始 1,120 道中，5 道重复题干、10 道引用原仓库未发布的 WebP 文件，因此没有导入。
- 全部跳过 209 道：117 道同学科重复题干、92 道缺图。重复标准遵循官方校验器，不合并不同选项；详见报告。题库不是人工重新审题或重新出题。
- 官方题库校验器（当前版本只接受 URL 配图）在临时副本上校验通过；内嵌 PNG 字段另按当前 App 文档校验格式/大小。未在真实电视导入验证。

## 使用

- 优先打开 `banks/grade-03/`，三年级按学科（chinese、math、english、science、morality、coding）分目录，学科内按**选择题**、**填空及主观题**、**配图题**分文件。题目内保留学科、年级、册别。
- 在电视家长管理面板（`http://电视IP:8099/admin/`）→ 题库 → 导入 → 选择 JSON 文件，先预览再确认。逐个导入，不要把统计报告当题库。
- 电视遥控器优先用选择题文件。填空题使用源答案（以及源提供的可接受写法）；不把数值问题强行改成选择题。
- 配图题使用离线 PNG 数据，不依赖公网或本地 HTTP 服务；需使用支持内嵌 base64 PNG 的 StudyOnTV 版本。若旧版不支持，可先导入非配图题；不建议直接丢弃图而保留依赖图的题干。
- 所有题目携带稳定且带 taxonomy 前缀的 ID。重复导入可能更新同 ID 的题目；没有修改现有电视数据。
- 初高中其他文件按源 grade 数值分组；高中源级别 10–16 是原数据课程序号，不简单等同于普通年级。以题库的学科和册别为准。

## 目录

- `banks/grade-XX/`：分年级、学科、题型的独立可导入 JSON。
- `banks-report.json`：统计、文件 SHA256、跳过题详情。
- `source-data/`：固定版本的原题库和知识点映射；`revision.txt` 记录源提交。
- `convert.py`：转换脚本，默认转换所有现有源级别；`--grades 3` 仅转换三年级。
- `validate.py`：对照原始题干/解析/答案、ID、文件长度/哈希、内嵌 PNG 格式，并调用固定版本官方题库仓库校验脚本。
- `SOURCE-LICENSE.txt`：源授权（CC BY-NC 4.0）；`tools/`：官方校验器及其 CC BY 4.0 许可。

## 重新生成

Python 3.10+；无配图转换仅用标准库。开启配图可使用 rsvg-convert（macOS 可通过 Homebrew 安装 librsvg）或 CairoSVG/Pillow；建议安装支持中文的字体。
默认输出目录已有文件时会拒绝覆盖。使用新输出目录：

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python convert.py --grades 3 --images --output banks-new
# 校验当前已生成 banks/（需 Node.js）
python validate.py
```

转换不执行源数据中的 verify 表达式或任何上游脚本；将源选择键映射为零基下标、原难度映射到 1–4 星。保留源题序和选项序，避免影响含“以上”等关联选项。不可安全转换的题及同批重复题干记录在报告中，不伪造答案或图片。

源数据：[cn-math-taxonomy](https://github.com/xiaoyang111222/cn-math-taxonomy)（贡献者 xiaoyang111222 等）；修改内容：题库格式、学科/年级标签、难度映射、配图栅格化和重复题干排除。原项目授权：[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)。

## 自动同步 GitHub Releases

本仓库只提交转换器、校验器和 CI 工作流；生成的本地题库和上游快照不进入 Git 历史，以避免每次更新积累数十 MB 二进制配图。GitHub Release 保存可直接下载的实际题库（历史版本也保留）。

- `.github/workflows/sync-banks.yml` 每天北京时间 10:17 检查上游 main 分支，也能手动执行；转换器或工作流代码改动并推送 main 时触发。
- 固定上游提交 SHA 后下载 topics/questions JSON，核对 LICENSE；仅数据/转换器发生变化时创建 `taxonomy-<内容指纹前20位>` tag，tag 指向本仓库用于转换的提交，Release 明确记录上游及转换器 SHA。
- 转换、官方结构验证、源答案映射验证、配图大小检查、打包和 SHA256 校验全部通过后，先建立 draft 并上传资产，再标记为 Latest。失败不覆盖历史正式发布；许可证变化、未知转换错误等导致工作流失败，需人工审查。
- Release 附件含全部题库 ZIP、每个源年级 ZIP、三年级独立学科/题型 JSON、统计、原许可证及校验清单。重复内容不会再次发布。
- `workflow_dispatch` 的 `preview_only` 会生成测试工件而不创建 Release。私人仓库可以下载 ZIP 后在电视手动导入；公开仓库才能方便直接粘贴无鉴权的 Release 资产链接。Github 发布不会自动修改电视上的题库。
- StudyOnTV 的导入去重语义与版本有关，跨学科同题干可能在电视上去重；配图题需客户端支持内嵌 PNG。尚未做真实电视导入测试。

本地已有完整题库时无需下载上游；`python3 validate.py` 校验，`python3 scripts/release.py package --output dist-new` 生成发布附件。
