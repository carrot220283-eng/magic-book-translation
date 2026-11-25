# 术语表模板（开工前 10 分钟填完，全书只认这一份）

放在工程目录：`<proj>/<book>_GLOSSARY.md`。开工后**不再改裁决**，只允许追加。
两位以上译者时，这份文件是唯一口径；术语漂移（"锥形牌/梯形牌"）一旦发生，返工量按整本书算。

## 1. 不译清单（照抄本书实际用词）

| 类别 | 本书实际写法 | 处理 |
|---|---|---|
| 书名 | The Sphinx / Genii / Linking Ring | 保留英文，首次出现可括注中文刊名 |
| 公司/机构 | Tarbell System, Inc. / Abbott's | 保留英文 |
| 人名 | Al Baker / Bob Cassidy / Slydini | 保留英文，不音译（用户明确项） |
| 流程/招式名 | The KNOT / Rotator Shifts | 保留英文 |
| 字段标签 | EFFECT: / METHOD: / PREPARATION: / SECRET AND PATTER: | 保留英文，或按既有书统一为中文标签（本项目统一转"效果/方法/准备/手法与说词"时需全书一致） |
| 图注编号 | PHOTOGRAPH 12. / Figure 7 | 编号保留英文格式 |
| 原书页码 | 97 / xiv | 不译、不重排，丢弃 |

## 2. 必译但需统一的中文（地名/机构性名词）

国名、城市、民族名按已交付书惯例汉化：Egypt 埃及、India 印度、China 中国、Japan 日本、
Europe 欧洲、Rome 罗马、Chicago 芝加哥、London 伦敦。街道、店名、船名一律不译。

## 3. 魔术术语（保留英文；本表用于"统一拼写"，不是翻译表）

| 英文（固定写法） | 禁止译法 | 备注 |
|---|---|---|
| dribble | 滴牌 | 单手落牌 |
| riffle shuffle | 拨洗 | |
| overhand shuffle | 过手洗牌 | |
| faro / in-faro / out-faro | 法罗 | 全书只用 faro 系列 |
| faro control | 法罗控制 | |
| break / jog / in-jog / out-jog | 断口 / 内推 / 外错位 | |
| spread | 展牌 | |
| palm | 掌藏 | |
| pass | 移牌 | |
| double lift | 双翻 | 首次可括注 |
| slip change / cull / packet / strip | — | |
| glimpse / force / crimp | 瞟牌 / 迫牌 / 折角 | |
| gaff / servante / thumb tip | 机关牌 / 暗台 / 拇指套 | |
| tapered deck / stripper deck | 锥形牌 / 梯形牌 | 二选一后全书统一 |

> 学生/读者群体里已有通行中文名的（double lift 双翻、thumb tip 拇指套），首次出现写
> `double lift（双翻）`，之后只用英文。

## 4. 本次新增条目（译者遇到就追加，标页号）

| 英文 | 中文 | 页 | 谁定的 |
|---|---|---|---|
|  |  |  |  |

## 5. 收尾检查

1. 全书 grep 每个不译条目，确认没有一处被译成中文（尤其标题、图注）。
2. 全书 grep 每个中文译名，确认没有第二种写法（同义词、简繁混用）。
3. 全书搜 `double lift（`，确认括注只出现一次。
4. 术语漂移报告写进交付说明，别默默改。
