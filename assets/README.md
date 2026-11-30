# 练习素材

| 文件 | 来源 | 内容 |
| --- | --- | --- |
| `clip_a.mp4` | PLOS ONE 附录录像 S3 | 固定裁取篮球的飞行视野，共 116 帧。供任务一、二和四使用。 |
| `clip_b.mp4` | PLOS ONE 附录录像 S7 | 固定裁取另一段投篮的飞行视野，共 101 帧。供任务四独立复验。 |
| `reference_bag/` | 由片段 A 逐帧生成 | 包含 116 条原图消息和 116 条参考检测消息。使用固定历史时间戳，可按 `reference_frames.csv` 对照。 |

片段 A 从 0 开始计帧，80 帧可见，94 帧完全出画，104 帧重新入画。检测器只用于这些验收阶段与系统行为练习，视频其他帧的识别表现不作为本节评分指标。

原录像由 Frane Erčulj 和 Erik Štrumbelj 发布，见论文 [Basketball Shot Types and Shot Success in Different Levels of Competitive Basketball](https://doi.org/10.1371/journal.pone.0128885) 的 S3 和 S7 附录，许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。两段视频做了固定画面裁剪、缩放至 416×300 及 30 FPS 转码；参考录包从转码后的 A 逐帧生成。`sources.json` 保留原始素材页、裁剪坐标和转码文件校验值。
